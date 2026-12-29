// SPDX-License-Identifier: GPL-3.0-or-later
#include "engine.h"
#include "pria.h"
#include "engine_filters.h"
#include <string.h>

// The ESP normally sends mono to the TAS5825M after a three-sample
// woofer delay. Recreate both independent paths without that chip.
enum { RATE=44100, BLOCK=32, Q=27 };
typedef struct { int32_t x1, x2, y1, y2, err1, err2; } section;
static struct {
    enum { STOPPED, RUNNING, FAULT } state;
    section bank[sizeof filters/sizeof *filters];
    int16_t delay[3];
    unsigned cursor, faults, trim;
    float gain, goal, increment;
    unsigned remaining;
    pria_voice_t voice;
} e;

void engine_stop(void) {
    pria_enable(false);
    memset(&e,0,sizeof e);
}

bool engine_begin(unsigned rate, bool smooth, unsigned attenuation) {
    engine_stop();
    if (rate!=RATE || attenuation>24) return false;
    e.voice=smooth ? PRIA_SMOOTH : PRIA_TRIAL;
    e.trim=attenuation;
    pria_set_voice(e.voice);
    pria_trim(attenuation);
    e.faults=pria_faults();
    e.gain=e.goal=1.f;
    pria_enable(true);
    e.state=RUNNING;
    return true;
}

bool engine_fade(float gain, unsigned frames) {
    if (e.state!=RUNNING || !(gain>=0.f && gain<=1.f) || frames>RATE) {
        engine_stop();
        return false;
    }
    e.goal=gain;
    e.remaining=frames;
    if (frames) e.increment=(gain-e.gain)/frames;
    else e.gain=gain;
    return true;
}

bool engine_trim(unsigned attenuation) {
    if (e.state!=RUNNING || attenuation>24) {
        engine_stop();
        return false;
    }
    e.trim=attenuation;
    pria_trim(attenuation);
    return true;
}

// Direct form I. Coefficients are Q27, samples Q29. The generator bounds
// each sum of absolute coefficients below 8, so even five products and
// the rounding residuals fit in int64_t. Two zeros at DC keep the
// low-frequency sections from amplifying their own rounding error.
// Process one section across the block so its history stays in registers.
_Static_assert((-INT64_C(2)>>1)==-1, "Arithmetic right shift required");
static bool path(unsigned ch, int32_t *v, size_t n) {
    for (unsigned i=filter_start[ch];i<filter_start[ch+1];i++) {
        const int32_t *k=filters[i];
        const int32_t b0=k[0],b1=k[1],b2=k[2],a1=k[3],a2=k[4];
        section *s=&e.bank[i];
        int32_t x1=s->x1,x2=s->x2,y1=s->y1,y2=s->y2,err1=s->err1,err2=s->err2;
        for (size_t j=0;j<n;j++) {
            // Each residual is at most 2^26. Combine the two in 32 bits.
            int64_t acc=(int64_t)b0*v[j]+(int64_t)b1*x1+(int64_t)b2*x2
                       +(int64_t)a1*y1+(int64_t)a2*y2+(2*err1-err2);
            const int64_t one=INT64_C(1)<<Q;
            // Round to nearest. Subtract one on negative ties so both
            // signs round away from zero without 64-bit signed division.
            int64_t next=(acc+one/2-(acc<0))>>Q;
            if (next>INT32_MAX || next<INT32_MIN) return false;
            err2=err1;
            err1=(int32_t)(acc-next*one);
            x2=x1; x1=v[j];
            y2=y1; y1=v[j]=(int32_t)next;
        }
        *s=(section){x1,x2,y1,y2,err1,err2};
    }
    return true;
}

// render() bounds x to [-1, 1]. Round half steps away from zero, including
// negative samples. Positive full scale has no exact signed 16-bit code.
static int16_t pcm16(float x) {
    float scaled=x*32768.f;
    int32_t q=(int32_t)scaled;
    float fraction=scaled-q;
    q+=(fraction>=.5f)-(fraction<=-.5f);
    return q>INT16_MAX ? INT16_MAX : (int16_t)q;
}

static bool render(const int16_t *in, void *out, size_t n, unsigned rate, bool packed) {
    int16_t mono[2*BLOCK];
    int32_t values[2][BLOCK];
    if (!in || !out || rate!=RATE || e.state!=RUNNING || !pria_enabled() ||
        pria_voice()!=e.voice || pria_trim_steps()!=e.trim || pria_faults()!=e.faults)
        goto fail;
    for (size_t pos=0;pos<n;) {
        size_t count=n-pos<BLOCK ? n-pos : BLOCK;
        for (size_t i=0;i<count;i++) {
            size_t p=2*(pos+i);
            mono[2*i]=mono[2*i+1]=(int16_t)(((int32_t)in[p]+in[p+1])/2);
        }
        pria_process(mono,count,rate);
        if (pria_faults()!=e.faults) goto fail;
        for (size_t i=0;i<count;i++) {
            int16_t woofer=e.delay[e.cursor];
            e.delay[e.cursor]=mono[2*i];
            e.cursor=(e.cursor+1)%3;
            values[0][i]=(int32_t)woofer*16384;
            values[1][i]=(int32_t)mono[2*i+1]*16384;
        }
        if (!path(0,values[0],count) || !path(1,values[1],count)) goto fail;
        for (size_t i=0;i<count;i++) {
            size_t p=2*(pos+i);
            float pair[2]={values[0][i]*output_scale[0],values[1][i]*output_scale[1]};
            if (!(pair[0]>=-1.f && pair[0]<=1.f && pair[1]>=-1.f && pair[1]<=1.f)) goto fail;
            if (e.remaining) {
                e.gain+=e.increment;
                if (!--e.remaining) e.gain=e.goal;
                else if (e.increment>0 && e.gain>e.goal) e.gain=e.goal;
                else if (e.increment<0 && e.gain<e.goal) e.gain=e.goal;
            }
            pair[0]*=e.gain;
            pair[1]*=e.gain;
            if (packed) {
                int16_t *samples=out;
                samples[p]=pcm16(pair[0]);
                samples[p+1]=pcm16(pair[1]);
            } else {
                float *samples=out;
                samples[p]=pair[0];
                samples[p+1]=pair[1];
            }
        }
        pos+=count;
    }
    return true;
fail:
    if (out) memset(out,0,2*n*(packed ? sizeof(int16_t) : sizeof(float)));
    e.state=FAULT;
    pria_enable(false);
    return false;
}

bool engine_render(const int16_t *in, float *out, size_t n, unsigned rate) {
    return render(in,out,n,rate,false);
}

bool engine_render_s16(const int16_t *in, int16_t *out, size_t n, unsigned rate) {
    return render(in,out,n,rate,true);
}
