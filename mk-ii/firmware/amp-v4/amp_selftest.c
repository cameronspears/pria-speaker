// SPDX-License-Identifier: GPL-3.0-or-later
// Standalone diagnostic build only. No board I/O or audio device.
#include "amp_startup.h"
#include "pria.h"
#include <string.h>

#ifdef AMP_B1X_TEST
#include "audio_core_api.h"
#include "amp_b1x.h"
#endif

enum { FRAMES=256 };
static int16_t pcm[FRAMES*2];

static bool silent(void) {
    for (unsigned i=0;i<2*FRAMES;i++) if (pcm[i]) return false;
    return true;
}

// Simulated pins and a single DMA slot. Reject every out-of-order operation.
enum wire_state { COLD, HELD, EMPTY, READY, PLAYING, BAD_ORDER };
enum defect { NONE, HOLD_FAIL, CONFIG_FAIL, CLOCK_LOSS, QUEUE_FAIL, TRIP, RELEASE_FAIL };
static enum wire_state wire;
static enum defect defect;
static unsigned queued, released;

bool amp_hw_hold(void) {
    if (wire!=BAD_ORDER) wire=HELD;
    return defect!=HOLD_FAIL;
}

bool amp_hw_stop(void) {
    wire=wire==HELD ? EMPTY : BAD_ORDER;
    queued=0;
    return wire==EMPTY;
}

bool amp_hw_prepare(void) {
    if (wire!=EMPTY || defect==CONFIG_FAIL) return false;
    wire=READY;
    return true;
}

bool amp_hw_healthy(bool held) {
    return wire==(held ? READY : PLAYING) && defect!=CLOCK_LOSS;
}

bool amp_hw_queue(const void *data, size_t bytes) {
    if (data!=pcm || bytes!=sizeof pcm || defect==QUEUE_FAIL)
        return false;
    if (wire==READY && amp_status()!=AMP_ACTIVE && !silent()) return false;
    queued+=FRAMES;
    if (defect==TRIP && queued>=PRIA_DELAY) defect=CLOCK_LOSS;
    return true;
}

bool amp_hw_release(void) {
    ++released;
    if (defect==RELEASE_FAIL) return false;
    if (queued<PRIA_DELAY || !amp_hw_healthy(true)) wire=BAD_ORDER;
    else wire=PLAYING;
    return wire==PLAYING;
}

static int check_startup(void) {
    amp_input in={10,0,44100,2,16};
    const uint32_t start=UINT32_MAX-100;
    for (int i=HOLD_FAIL;i<=RELEASE_FAIL;i++) {
        defect=(enum defect)i;
        in.session++;
        released=0;
        if (amp_open(in.session,true,0,start)) {
            if (i<=CLOCK_LOSS) return 20;
            for (in.first_frame=0;in.first_frame<PRIA_DELAY;in.first_frame+=FRAMES) {
                memset(pcm,0x55,sizeof pcm);
                uint32_t ms=start+in.first_frame*1000/44100;
                if (amp_feed(&in,pcm,sizeof pcm,ms)==AMP_FAULT) break;
            }
            if (!silent()) return 21;
        } else if (i>CLOCK_LOSS) return 22;
        if (amp_status()!=AMP_FAULT || wire!=EMPTY || queued || released!=(i==RELEASE_FAIL))
            return 23;
    }
    defect=NONE;
    for (int test=0;test<5;test++) {
        in.session++;
        in.rate=44100;
        released=0;
        if (!amp_open(in.session,false,24,start)) return 24;
        uint32_t ms=start;
        for (in.first_frame=0;in.first_frame<PRIA_DELAY+FRAMES;in.first_frame+=FRAMES) {
            memset(pcm,0x55,sizeof pcm);
            ms=start+in.first_frame*1000/44100;
            amp_stage want=in.first_frame+FRAMES<PRIA_DELAY ? AMP_PRIMING : AMP_ACTIVE;
            if (amp_feed(&in,pcm,sizeof pcm,ms)!=want) return 25;
        }
        if (wire!=PLAYING || released!=1 || !amp_adjust(in.session,30)) return 26;
        switch (test) {
        case 0:
            if (amp_tick(ms+19)!=AMP_ACTIVE || amp_tick(ms+20)!=AMP_FAULT) return 27;
            break;
        case 1:
            defect=CLOCK_LOSS;
            if (amp_tick(ms+1)!=AMP_FAULT) return 28;
            defect=NONE;
            break;
        case 2:
            in.rate=48000;
            if (amp_feed(&in,pcm,sizeof pcm,ms+6)!=AMP_FAULT || !silent()) return 29;
            break;
        case 3:
            if (amp_adjust(in.session-1,0)) return 30;
            break;
        case 4:
            if (amp_close()!=AMP_MUTED) return 31;
            break;
        }
        if (wire!=EMPTY || queued || amp_status()!=(test==4 ? AMP_MUTED : AMP_FAULT))
            return 32;
    }
    return 0;
}

// Run once from a cold start. A nonzero result identifies the failed check.
int amp_selftest(void) {
    amp_input in={1,0,44100,2,16};
#ifdef AMP_B1X_TEST
    static AudioCoreContext core;
    AudioCoreSink *sink=&core.AudioSink[AUDIO_DAC0_SINK_NUM];
    sink->Enable=true;
    sink->PcmFormat=2;
    sink->LeftVol=sink->RightVol=sink->LeftCurVol=sink->RightCurVol=4096;
    sink->PcmOutBuf=pcm;
#define PROCESS() amp_dac0(&core,&in,FRAMES,sizeof pcm)
#else
#define PROCESS() amp_process(&in,pcm,sizeof pcm)
#endif
    memset(pcm,0x55,sizeof pcm);
    if (PROCESS()!=AMP_MUTED || !silent()) return 1;
    if (!amp_start(in.session,true,0)) return 2;
    uint32_t rng=1;
    // Hash each signed sample as one 16-bit word, independent of byte order.
    // The expected value comes from the original Mac output for these blocks.
    uint32_t signature=UINT32_C(2166136261);
    unsigned nonzero[2]={0};
    for (unsigned block=0;block<96;block++) {
        for (unsigned i=0;i<2*FRAMES;i++) {
            rng=rng*1664525u+1013904223u;
            pcm[i]=(int16_t)((int32_t)(rng>>16)-32768);
        }
        if (block==48 && !amp_volume(in.session,0)) return 3;
        amp_stage expected=in.first_frame+FRAMES<PRIA_DELAY ? AMP_PRIMING : AMP_ACTIVE;
        if (PROCESS()!=expected) return 4;
        for (unsigned i=0;i<2*FRAMES;i++) {
            if (in.first_frame+i/2<PRIA_DELAY && pcm[i]) return 5;
            if (pcm[i]<-2068 || pcm[i]>2068) return 6;
            nonzero[i%2]+=(pcm[i]!=0);
            signature=(signature^(uint16_t)pcm[i])*UINT32_C(16777619);
        }
        in.first_frame+=FRAMES;
    }
    if (!nonzero[0] || !nonzero[1]) return 7;
    if (signature!=UINT32_C(0xe620eec8)) return 15;
    in.first_frame+=FRAMES;
    if (PROCESS()!=AMP_FAULT || !silent()) return 8;
    in.first_frame-=FRAMES;
    memset(pcm,0x55,sizeof pcm);
    if (PROCESS()!=AMP_FAULT || !silent()) return 9;
    if (!amp_start(++in.session,false,72)) return 10;
    in.first_frame=0;
    for (unsigned block=0;block<48;block++) {
        if (PROCESS()==AMP_FAULT || !silent()) return 11;
        in.first_frame+=FRAMES;
    }
#ifdef AMP_B1X_TEST
    sink->LeftVol=2048;
    memset(pcm,0x55,sizeof pcm);
    if (PROCESS()!=AMP_FAULT || !silent()) return 12;
    if (!amp_start(++in.session,true,72)) return 13;
    sink->LeftVol=4096;
    sink->RightMuteFlag=true;
    memset(pcm,0x55,sizeof pcm);
    if (PROCESS()!=AMP_MUTED || !silent()) return 14;
#endif
    amp_mute();
    return check_startup();
}

#ifndef AMP_RESET_TEST
int main(void) { return amp_selftest(); }
#endif
