// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#define PRIA_DELAY_MS 200u
#define PRIA_DELAY (44100u*PRIA_DELAY_MS/1000u)
#define PRIA_DB 10.0f
void pria_trim(unsigned half_db);
unsigned pria_trim_steps(void);
unsigned pria_upper_milli(void);
unsigned pria_kick_milli(void);
void pria_process(int16_t *pcm, size_t frames, uint32_t rate);
void pria_reset(void);
void pria_enable(bool on);
typedef enum { PRIA_ORIGINAL, PRIA_CUT, PRIA_BALANCED, PRIA_DYNAMIC, PRIA_CLARITY, PRIA_CONCERT, PRIA_TRIAL, PRIA_SMOOTH } pria_voice_t;
bool pria_activate(pria_voice_t voice);
void pria_set_voice(pria_voice_t voice);
pria_voice_t pria_voice(void);
void pria_presence(bool cut);
bool pria_presence_active(void);
bool pria_enabled(void);
unsigned pria_gain_milli(void);
unsigned pria_relief_milli(void);
unsigned pria_blocks(void);
unsigned pria_cut_blocks(void);
unsigned pria_max_um(void);
unsigned pria_faults(void);

typedef enum { PRIA_FREE, PRIA_TRAVEL, PRIA_PEAK, PRIA_PCM, PRIA_RMS,
               PRIA_RELEASE, PRIA_CAUSES } pria_cause_t;
unsigned pria_cause_blocks(unsigned band, unsigned cause);
