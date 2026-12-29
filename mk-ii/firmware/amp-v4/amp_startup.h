// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "amp_v4.h"

// One audio task owns these calls. A separate hardware interlock must mute
// immediately on FAULTZ or a stalled task. Poll even when audio stops arriving.
bool amp_open(uint32_t session, bool smooth, unsigned attenuation, uint32_t now_ms);
amp_stage amp_tick(uint32_t now_ms);
amp_stage amp_feed(const amp_input *in, void *pcm, size_t bytes, uint32_t now_ms);
bool amp_adjust(uint32_t session, unsigned attenuation);
amp_stage amp_close(void);

// Implemented by the board port. No default pin numbers or active levels.
// Hold must assert and confirm physical mute before touching the audio path.
// Stop must be safe before initialization and after a partial start.
bool amp_hw_hold(void);
bool amp_hw_stop(void);
bool amp_hw_prepare(void);
bool amp_hw_healthy(bool held);
bool amp_hw_queue(const void *pcm, size_t bytes);
bool amp_hw_release(void);

// Bare B1X port. The board owner must first confirm the physical clocks, pin
// mux, DAC0 routing, fault interlock and distinct DMA channels. Do not infer
// logic levels from chip names. A transistor on the board can invert a line.
typedef struct {
    enum { NO_BANK, BANK_A, BANK_B } bank;
    uint8_t bit;
    enum { NO_POLARITY, ASSERT_HIGH, ASSERT_LOW } polarity;
} amp_pin;

// A blank route cannot access registers. The reference build selects no pins.
typedef struct {
    enum { NO_RECEIVER, A31_I2S0, A31_I2S1 } receiver;
    enum { NO_CLOCK, A31_CLOCK, B1_CLOCK } clock_source;
    amp_pin hold, trip;
    bool (*confirm)(bool held);   // Read physical mute independently, without changing it.
    bool (*safe)(void);           // Supply, source, interlock and sole clock owner.
    bool (*locked)(void);         // Both clocks are stable and in sync.
} amp_route;
extern const amp_route amp_wiring;
amp_stage amp_receive(const amp_input *stamp, uint16_t frames, uint32_t now_ms);
