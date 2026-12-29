// SPDX-License-Identifier: GPL-3.0-or-later
#include "amp_startup.h"
#include <string.h>

// Longest accepted block is 512 frames at 44.1 kHz, about 11.6 ms.
// This software deadline is a bench setting, independent of source volume.
enum { TIMEOUT_MS = 20 };
static uint32_t last_ms;

static amp_stage stop(amp_stage reason) {
    bool held=amp_hw_hold();
    if (!amp_hw_stop() || !held || reason==AMP_FAULT) return amp_fault();
    amp_mute();
    return AMP_MUTED;
}

amp_stage amp_close(void) { return stop(AMP_MUTED); }

bool amp_open(uint32_t session, bool smooth, unsigned attenuation, uint32_t now_ms) {
    if (amp_close()!=AMP_MUTED) return false;
    if (!amp_start(session,smooth,attenuation) ||
        !amp_hw_prepare() || !amp_hw_healthy(true)) {
        stop(AMP_FAULT);
        return false;
    }
    last_ms=now_ms;
    return true;
}

bool amp_adjust(uint32_t session, unsigned attenuation) {
    if (amp_volume(session,attenuation)) return true;
    stop(AMP_FAULT);
    return false;
}

amp_stage amp_tick(uint32_t now_ms) {
    amp_stage stage=amp_status();
    if ((stage==AMP_PRIMING || stage==AMP_ACTIVE) &&
        (now_ms-last_ms>=TIMEOUT_MS || !amp_hw_healthy(stage==AMP_PRIMING)))
        return stop(AMP_FAULT);
    return stage;
}

amp_stage amp_feed(const amp_input *in, void *pcm, size_t bytes, uint32_t now_ms) {
    amp_stage before=amp_tick(now_ms);
    if (before==AMP_FAULT || before==AMP_MUTED) {
        if (pcm) memset(pcm,0,bytes);
        return before;
    }
    amp_stage next=amp_process(in,pcm,bytes);
    bool held=before==AMP_PRIMING;
    if ((next!=AMP_PRIMING && next!=AMP_ACTIVE) ||
        !amp_hw_healthy(held) || !amp_hw_queue(pcm,bytes) || !amp_hw_healthy(held) ||
        (held && next==AMP_ACTIVE && !amp_hw_release())) {
        stop(AMP_FAULT);
        if (pcm) memset(pcm,0,bytes);
        return AMP_FAULT;
    }
    last_ms=now_ms;
    return next;
}
