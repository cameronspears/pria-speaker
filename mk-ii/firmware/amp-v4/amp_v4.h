// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

// Audio thread only. The board owns physical mute, DMA and source selection.
// Supply the last signed, interleaved stereo mix, including any system sounds.
typedef enum { AMP_MUTED, AMP_PRIMING, AMP_ACTIVE, AMP_FAULT } amp_stage;
typedef struct {
    uint32_t session;       // Fresh, nonzero ID for each confirmed A31 stream.
    uint32_t first_frame;   // Input clock counter relative to start, modulo 2^32.
    uint32_t rate;
    uint16_t channels, bits;
} amp_input;

amp_stage amp_status(void);
void amp_mute(void);
amp_stage amp_fault(void);
// Attenuation in half dB, 0..192. Boot and reconnect cap volume at -12 dB
// before an additional fixed -24 dB bench reduction. Only pass live, explicit
// volume gestures to amp_volume, never a cached source volume on reconnect.
bool amp_start(uint32_t session, bool smooth, unsigned attenuation);
bool amp_volume(uint32_t session, unsigned attenuation);
// Pass the actual writable byte count. The same buffer receives woofer and
// tweeter pairs. Drop the buffer and assert physical mute on any fault.
amp_stage amp_process(const amp_input *input, void *pcm, size_t bytes);
