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
if (root/'version.txt').read_text().strip() not in ('0.3.0','0.3.0-pria8eq','0.3.0-pria8b','0.3.0-pria8d','0.3.0-pria8e','0.3.0-pria8f'):
    raise ValueError('Check firmware version')
(root/'version.txt').write_text('0.3.0-pria8f\n')
for name in ('pria.c','pria.h','pria_web.h','pria_model.h'):
    shutil.copyfile(here/name,audio/name)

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
    pria_activate(PRIA_DYNAMIC);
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
