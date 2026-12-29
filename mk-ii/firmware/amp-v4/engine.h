// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

// Single audio thread, one speaker. Begin also resets after a gap or fault.
// No hardware I/O. Supply stereo pairs at 44.1 kHz, with trim in half dB.
// Output pairs are normalized electrical demands [woofer, tweeter] for
// the reference amplifier. Never connect an uncalibrated output to a driver.
bool engine_begin(unsigned rate, bool smooth, unsigned attenuation);
// Controller trim for the top 12 dB. Any remaining attenuation is applied downstream.
bool engine_trim(unsigned attenuation);
// Common gain after the crossover and before quantization. Begin sets unity.
// Zero frames sets the level immediately. Otherwise interpolate per frame.
bool engine_fade(float gain, unsigned frames);
bool engine_render(const int16_t *stereo, float *drivers, size_t frames, unsigned rate);
// PCM16 bench adapter. Interleaved [woofer, tweeter] at reference gain.
// Input and output may be the same buffer. Other overlaps aren't supported.
// Errors silence this block and latch the fault until engine_begin.
bool engine_render_s16(const int16_t *stereo, int16_t *drivers, size_t frames, unsigned rate);
void engine_stop(void);
