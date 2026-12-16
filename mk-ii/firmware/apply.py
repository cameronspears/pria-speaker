# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply to a disposable airplay-esp32 source copy at 35be6fc."""
import shutil, sys
from pathlib import Path
here=Path(__file__).resolve().parent
import subprocess

if len(sys.argv)!=2:
    raise SystemExit('Usage: python3 apply.py PATH_TO_AIRPLAY_ESP32')
root=Path(sys.argv[1]).resolve()
rev=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
if rev!='35be6fcb58f7224a50b9f8500482fa8a2a989307':
    raise SystemExit('Use the airplay-esp32 revision in setup.md')
if subprocess.check_output(['git','status','--porcelain'],cwd=root):
    raise SystemExit('Start with a clean upstream checkout')
audio=root/'main/audio'
web=root/'main/network/web_server.c'
source=audio/'audio_output.c'
cmake=root/'main/CMakeLists.txt'
def replace(path,needle,replacement,count=1):
    text=path.read_text()
    if text.count(needle)!=count:
        raise ValueError(f'Unexpected firmware base: {path} {needle}')
    path.write_text(text.replace(needle,replacement))
if (root/'version.txt').read_text().strip() != '0.3.0':
    raise ValueError('Check firmware version')
(root/'version.txt').write_text('0.3.0-pria11c\n')
for name in ('pria.c','pria.h','pria_web.h','pria_model.h'):
    shutil.copyfile(here/name,audio/name)

# Keep the recycle boundary current during continuous playback too.
replace(audio/'audio_scheduler.c','\n  if (step_active(scheduler)) {','''\n  // A packet can arrive after its missing samples were concealed.
  // Reclaim it on ring reuse. reserve() still protects unread and pinned slots.
  audio_timeline_set_playback_floor(timeline, scheduler->epoch,
                                    scheduler->cursor_rtp);
  if (step_active(scheduler)) {''')
replace(cmake,'"audio/audio_delay.c"','"audio/audio_delay.c" "audio/pria.c"')
replace(source,'#include "audio_delay.h"','''#include "audio_delay.h"
#include "pria.h"
#include "esp_system.h"
#if !defined(CONFIG_BOARD_LOUDER_ESP32_S3_PLUS) || defined(CONFIG_I2S_32BIT_OUTPUT) || !defined(CONFIG_DAC_CONTROLS_VOLUME)
#error Pria needs the S3 Plus with 16-bit I2S and DAC volume
#endif''')
replace(source,'static const void *delayed(void *words, size_t frames) {','''static const void *delayed(void *words, size_t frames) {
  pria_process((int16_t *)words, frames, s_output_rate);''')
# Run exactly once after the amplifier, mono routing and saved delays load.
replace(source,'  return ESP_OK;\n}\n\nvoid audio_output_start(void) {','''  // Keep the controller off after a crash or brownout.
  esp_reset_reason_t reason = esp_reset_reason();
  if (reason == ESP_RST_POWERON || reason == ESP_RST_SW || reason == ESP_RST_EXT)
    pria_activate(PRIA_TRIAL);
  return ESP_OK;
}

void audio_output_start(void) {''')
replace(source,'audio_delay_reset();','pria_reset(); audio_delay_reset();',3)
replace(source,'audio_delay_set_rate(rate);','pria_reset(); audio_delay_set_rate(rate);')
replace(source,'uint32_t audio_output_get_hardware_latency_us(void) {','''static uint32_t pria_latency(void) {
  return pria_enabled() && s_output_rate == 44100 ? PRIA_DELAY_MS*1000u : 0;
}

uint32_t audio_output_get_hardware_latency_us(void) {''')
replace(source,'return (uint32_t)((((uint64_t)(2 * I2S_DMA_DESC_NUM','return pria_latency() + (uint32_t)((((uint64_t)(2 * I2S_DMA_DESC_NUM')
replace(source,'*pipeline_us = (uint32_t)','*pipeline_us = pria_latency() + (uint32_t)')
replace(source,'if (audio_output_channel_mode_locked()) {\n    return;','if (pria_enabled() || audio_output_channel_mode_locked()) {\n    return;')
replace(web,'#include "audio_delay.h"','#include "audio_delay.h"\n#include "pria.h"')
replace(web,'static esp_err_t system_info_handler(', '#include "pria_web.h"\n\nstatic esp_err_t system_info_handler(')
replace(web,'  register_uri(&system_info_uri);','''  register_uri(&system_info_uri);
  httpd_uri_t drive = {.uri="/api/pria",.method=HTTP_GET,.handler=pria_handler};
  register_uri(&drive);
  // register_uri rewrites the handler and user_ctx. Never reuse a registered descriptor.
  httpd_uri_t toggle = {.uri="/api/pria",.method=HTTP_POST,.handler=pria_handler};
  register_uri(&toggle);''')
replace(web,'config.max_uri_handlers = 43;', 'config.max_uri_handlers = 45;')
for fn in ('channel_mode_post','digital_gain_post','bq_post','bq_revert','bq_commit'):
    pattern='static esp_err_t '+fn+'_handler(httpd_req_t *req) {'
    replace(web,pattern,pattern+'''
  if (pria_enabled()) {
    httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Disable Pria controller before editing DSP");
    return ESP_FAIL;
  }''')

# Keep the stock hardware volume law. Split its attenuation before and
# after prediction. The ADC is not used to estimate the volume setting.
dac=root/'components/dac_tas58xx/dac_tas58xx.c'
replace(dac, 'tas58xx_db_to_reg(tas58xx_map_volume_db(s_last_airplay_db))',
        'pria_volume_register()', 2)
replace(dac, '// DIG_VOL value this chip should hold', '''static bool s_pria;
extern void pria_trim(unsigned half_db);
void dac_pria_switch(bool enabled);

static uint8_t pria_volume_register(void) {
  const uint8_t reg = tas58xx_db_to_reg(tas58xx_map_volume_db(s_last_airplay_db));
  if (!s_pria || reg == DIG_VOL_MUTE) return reg;
  // A step is 0.5 dB. Digital output +12 dB, including the 2 dB mix reserve.
  unsigned steps = reg > DIG_VOL_0DB ? reg - DIG_VOL_0DB : 0;
  if (steps > 24) steps = 24;
  pria_trim(steps);
  return reg - 24 - steps;
}

// DIG_VOL value this chip should hold''')
replace(dac, '/* At 0 dB analog gain, full scale', '''void dac_pria_switch(bool enabled) {
  REG_LOCK();
  s_pria = enabled;
  if (!enabled) pria_trim(0);
  tas58xx_apply_volume_locked();
  REG_UNLOCK();
}

/* At 0 dB analog gain, full scale''')

# Reuse the chip's readback path under the existing register lock. A failed
# wake must stay silent even when a subsequent speaker-enable clears MUTE.
replace(dac, 'static esp_err_t bq_program_chain(void);', '''static esp_err_t bq_program_chain(void);
static bool pria_verify_wake(uint8_t volume);
static inline esp_err_t select_default_page(void);''')
replace(dac, '    tas58xx_write_reg(REG_DIG_VOL, tas58xx_dig_vol_reg(dev));',
        '''    const uint8_t volume = tas58xx_dig_vol_reg(dev);
    bool volume_ok = tas58xx_write_reg(REG_DIG_VOL, volume) == ESP_OK;''')
replace(dac, '    tas58xx_apply_input_mix();\n    bq_program_chain();', '''    if (!volume_ok || !reached_play || tas58xx_apply_input_mix() != ESP_OK ||
        bq_program_chain() != ESP_OK || !pria_verify_wake(volume)) {
      ESP_LOGE(TAG, "Pria: amplifier wake check failed, withholding output");
      if (select_default_page() == ESP_OK)
        tas58xx_write_reg(REG_DEVICE_CTRL2, CTRL2_HIZ | CTRL2_MUTE);
      return;
    }''')
replace(dac, 'esp_err_t dac_tas58xx_bq_readback(int dev, int ch, tas58xx_bq_readback_t *out) {',
'''static esp_err_t bq_read_locked(int dev, int ch, tas58xx_bq_readback_t *out);
esp_err_t dac_tas58xx_bq_readback(int dev, int ch, tas58xx_bq_readback_t *out) {''')
replace(dac, '''  s_cur = &s_devs[dev];
  const bool is_5805 = (s_cur->model == TAS58XX_MODEL_TAS5805M);
  const eq_bq_addr_t *addr =''', '''  s_cur = &s_devs[dev];
  esp_err_t result = bq_read_locked(dev, ch, out);
  s_cur = NULL;
  REG_UNLOCK();
  return result;
}

static esp_err_t bq_read_locked(int dev, int ch, tas58xx_bq_readback_t *out) {
  const bool is_5805 = (s_cur->model == TAS58XX_MODEL_TAS5805M);
  const eq_bq_addr_t *addr =''')
replace(dac, '''  select_default_page();
  s_cur = NULL;
  REG_UNLOCK();
  return err;
}

/* One big-endian word''', '''  esp_err_t restore = select_default_page();
  return err == ESP_OK ? restore : err;
}

static bool pria_verify_wake(uint8_t volume) {
  const int dev = cur_dev_index();
  uint8_t actual = 0;
  if (dev < 0 || dev >= TAS58XX_MAX_DEVICES || select_default_page() != ESP_OK ||
      tas58xx_read_reg(REG_DIG_VOL, &actual) != ESP_OK || actual != volume)
    return false;
  tas58xx_bq_readback_t *bank = malloc(sizeof(*bank));
  if (!bank) return false;
  bool ok = true;
  for (int ch = 0; ch < TAS58XX_BQ_CHANNELS && ok; ch++) {
    ok = bq_read_locked(dev, ch, bank) == ESP_OK && !bank->eq_bypassed &&
         (bank->ctrl2 & (CTRL2_MUTE | CTRL2_STATE_MASK)) == (CTRL2_MUTE | CTRL2_PLAY) &&
         memcmp(bank->actual, bank->expected, sizeof(bank->actual)) == 0;
  }
  free(bank);
  return ok;
}

/* One big-endian word''')
