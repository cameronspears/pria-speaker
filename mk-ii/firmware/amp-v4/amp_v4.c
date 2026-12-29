// SPDX-License-Identifier: GPL-3.0-or-later
#include "amp_v4.h"
#include "engine.h"
#include "pria.h"
#include <math.h>
#include <string.h>

enum { RATE=44100, MAX_FRAMES=512, RAMP=RATE/50, TRIM=24, QUIET=192 };
static struct {
    amp_stage stage;
    uint32_t session, next;
    unsigned priming, attenuation;
    float gain;
} amp;

amp_stage amp_status(void) { return amp.stage; }

static amp_stage halt(amp_stage stage) {
    engine_stop();
    amp.stage=stage;
    return stage;
}

void amp_mute(void) { halt(AMP_MUTED); }
amp_stage amp_fault(void) { return halt(AMP_FAULT); }

// The first 12 dB must reach the excursion model. Apply the rest equally
// to both channels. The bench reduction stays in place at every volume.
static float post_gain(unsigned attenuation) {
#ifdef AMP_PLAYER
    // Final level and peak limiting follow the woofer crossover in this build.
    return attenuation<=TRIM ? 1.f : 0.f;
#else
    unsigned extra=attenuation>TRIM ? attenuation-TRIM : 0;
    return powf(10.f,-0.025f*(48+extra));
#endif
}

bool amp_start(uint32_t session, bool smooth, unsigned attenuation) {
    if (!session || (amp.session && session-amp.session>=UINT32_C(0x80000000)) ||
        session==amp.session || attenuation>QUIET ||
        !engine_begin(RATE,smooth,TRIM) || !engine_fade(0.f,0)) {
        halt(AMP_FAULT);
        return false;
    }
    amp.session=session;
    amp.stage=AMP_PRIMING;
    amp.next=0;
    amp.priming=PRIA_DELAY;
    amp.attenuation=attenuation<TRIM ? TRIM : attenuation;
    amp.gain=post_gain(amp.attenuation);
    return true;
}

bool amp_volume(uint32_t session, unsigned attenuation) {
    if (session!=amp.session || attenuation>QUIET ||
        (amp.stage!=AMP_PRIMING && amp.stage!=AMP_ACTIVE)) {
        halt(AMP_FAULT);
        return false;
    }
    // Repeated volume reports must not keep restarting the ramp.
    if (attenuation==amp.attenuation) return true;
    float gain=post_gain(attenuation);
    if (!engine_trim(attenuation<TRIM ? attenuation : TRIM) ||
        (amp.stage==AMP_ACTIVE && gain!=amp.gain && !engine_fade(gain,RAMP))) {
        halt(AMP_FAULT);
        return false;
    }
    amp.attenuation=attenuation;
    amp.gain=gain;
    return true;
}

amp_stage amp_process(const amp_input *input, void *pcm, size_t bytes) {
    const size_t pair=2*sizeof(int16_t);
    size_t frames=bytes/pair;
    if (amp.stage==AMP_MUTED || amp.stage==AMP_FAULT) goto silence;
    if (!pcm || (uintptr_t)pcm%_Alignof(int16_t) || !input ||
        !frames || frames>MAX_FRAMES || bytes%pair ||
        input->session!=amp.session || input->first_frame!=amp.next ||
        input->rate!=RATE || input->channels!=2 || input->bits!=16) goto fault;

    int16_t *data=pcm;
    amp.next+=(uint32_t)frames;
    if (amp.stage==AMP_PRIMING) {
        size_t n=frames<amp.priming ? frames : amp.priming;
        if (!engine_render_s16(data,data,n,RATE)) goto fault;
        amp.priming-=n;
        if (amp.priming) return AMP_PRIMING;
        if (!engine_fade(amp.gain,RAMP)) goto fault;
        amp.stage=AMP_ACTIVE;
        data+=2*n;
        frames-=n;
    }
    if (frames && !engine_render_s16(data,data,frames,RATE)) goto fault;
    return amp.stage;

fault:
    halt(AMP_FAULT);
silence:
    if (pcm) memset(pcm,0,bytes);
    return amp.stage;
}
