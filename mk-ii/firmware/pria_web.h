// SPDX-License-Identifier: GPL-3.0-or-later
#include "pria.h"
#include "pria_model.h"
void dac_pria_switch(bool enabled);

// Physical slot -> saved woofer row. Keep the early signal above the
// low-level loss measured at 46–50 Hz. Never rewrite the saved profile.
static const uint8_t woofer_order[15]={0,9,1,6,2,5,3,4,7,8,10,11,12,13,14};

static bool pria_matches(bool ordered) {
    if (eq_ab_get() || dac_tas58xx_bq_get_flat() ||
        dac_tas58xx_get_device_count()!=1 || dac_tas58xx_is_pbtl(0) ||
        dac_tas58xx_bq_get_ganged(0) ||
        dac_tas58xx_get_mix(0)!=TAS58XX_MIX_MONO ||
        audio_output_get_channel_mode()!=AUDIO_CHANNEL_MONO ||
        dac_tas58xx_bq_device_sample_rate(0)!=44100 ||
        !audio_output_delay_supported() ||
        audio_delay_get_us(0)!=68 || audio_delay_get_us(1)!=0 ||
        !dac_tas58xx_get_analog_auto() ||
        dac_tas58xx_get_full_volume_db()!=0 ||
        dac_tas58xx_get_analog_gain_db()!=-2.5f ||
        dac_tas58xx_get_supply_mv()<23000 || dac_tas58xx_get_supply_mv()>25000)
        return false;
    for (int ch=0;ch<2;ch++) {
        tas58xx_bq_t row[15];
        if (dac_tas58xx_get_ch_mute(0,ch) ||
            dac_tas58xx_get_gain_db(0,ch)!=(ch?-5.f:0.f) ||
            !dac_tas58xx_bq_get(0,ch,row)) return false;
        for (int i=0;i<15;i++) {
            if (row[i].type!=TAS58XX_BQ_CUSTOM || row[i].invert) return false;
            for (int j=0;j<5;j++)
                if (row[i].coeff[j]!=expected[ch][ordered && ch==0 ? woofer_order[i] : i][j]) return false;
        }
    }
    return true;
}

static bool pria_order_woofer(void) {
    if (pria_matches(true)) return true;
    if (pria_enabled() || !pria_matches(false)) return false;
    // Keep both arrays off the small boot task stack. The driver mutes
    // while programming and the readback API sees the actual slot order.
    tas58xx_bq_t *rows=malloc(30*sizeof(*rows));
    if (!rows) return false;
    bool ok=dac_tas58xx_bq_get(0,0,rows);
    if (ok) {
        for (int i=0;i<15;i++) rows[15+i]=rows[woofer_order[i]];
        ok=dac_tas58xx_bq_set(0,0,rows+15)==ESP_OK;
        if (!ok) dac_tas58xx_bq_set(0,0,rows);
    }
    free(rows);
    return ok && pria_matches(true);
}

bool pria_activate(pria_voice_t voice) {
    if (pria_faults() || !pria_order_woofer()) return false;
    if (voice!=pria_voice()) pria_set_voice(voice);
    if (!pria_enabled()) {
        pria_enable(true);
        dac_pria_switch(true);
    }
    return true;
}

static esp_err_t pria_handler(httpd_req_t *req) {
    if (req->method==HTTP_POST) {
        char *body=recv_body(req,64);
        cJSON *obj=body?cJSON_Parse(body):NULL;
        free(body);
        const cJSON *param=cJSON_GetObjectItemCaseSensitive(obj,"enabled");
        const cJSON *eq=cJSON_GetObjectItemCaseSensitive(obj,"presence_cut");
        const cJSON *bass=cJSON_GetObjectItemCaseSensitive(obj,"balanced");
        const cJSON *dynamic=cJSON_GetObjectItemCaseSensitive(obj,"dynamic");
        const cJSON *clarity=cJSON_GetObjectItemCaseSensitive(obj,"clarity");
        const cJSON *concert=cJSON_GetObjectItemCaseSensitive(obj,"concert");
        const cJSON *trial=cJSON_GetObjectItemCaseSensitive(obj,"trial");
        const cJSON *smooth=cJSON_GetObjectItemCaseSensitive(obj,"smooth");
        bool valid=(!smooth || (cJSON_IsTrue(smooth) && !trial && !concert && !clarity && !dynamic && !bass && !eq && cJSON_IsTrue(param))) &&
                   (!trial || (cJSON_IsTrue(trial) && !concert && !clarity && !dynamic && !bass && !eq && cJSON_IsTrue(param))) &&
                   (!concert || (cJSON_IsTrue(concert) && !clarity && !dynamic && !bass && !eq && cJSON_IsTrue(param))) &&
                   (!clarity || (cJSON_IsTrue(clarity) && !dynamic && !bass && !eq && cJSON_IsTrue(param))) &&
                   (!dynamic || (cJSON_IsTrue(dynamic) && !bass && !eq && cJSON_IsTrue(param))) &&
                   cJSON_IsBool(param) && (!eq || cJSON_IsBool(eq)) &&
                   (!bass || (cJSON_IsTrue(bass) && !eq && cJSON_IsTrue(param)));
        bool want=cJSON_IsTrue(param);
        pria_voice_t voice=smooth ? PRIA_SMOOTH : trial ? PRIA_TRIAL : concert ? PRIA_CONCERT : clarity ? PRIA_CLARITY : dynamic ? PRIA_DYNAMIC : bass ? PRIA_BALANCED :
            eq ? (cJSON_IsTrue(eq) ? PRIA_CUT : PRIA_ORIGINAL) : pria_voice();
        cJSON_Delete(obj);
        if (!valid) return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Invalid enabled or EQ selection");
        if (pria_enabled()!=want || (want && voice!=pria_voice())) {
            if (playback_events_any_playing())
                return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Pause playback to switch");
            if (want) {
                if (!pria_activate(voice))
                    return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Check measured profile, rate and supply");
            } else {
                dac_pria_switch(false);
                pria_enable(false);
            }
        }
    }
    bool on=pria_enabled();
    char out[768];
    int used=snprintf(out,sizeof out,
        "{\"success\":true,\"enabled\":%s,\"presence_cut\":%s,\"balanced\":%s,\"dynamic\":%s,\"clarity\":%s,\"concert\":%s,\"trial\":%s,\"smooth\":%s,\"relief_milli\":%u,\"profile_ok\":%s,\"gain_milli\":%u,"
        "\"blocks\":%u,\"reduced_blocks\":%u,\"max_input_model_um\":%u,"
        "\"faults\":%u,\"underruns\":%u,\"delay_ms\":%u,\"upper_milli\":%u,\"kick_milli\":%u,\"trim_steps\":%u,\"ceiling_blocks\":[",
        on?"true":"false",(on && pria_presence_active())?"true":"false",(on && pria_voice()==PRIA_BALANCED)?"true":"false",(on && pria_voice()==PRIA_DYNAMIC)?"true":"false",(on && pria_voice()==PRIA_CLARITY)?"true":"false",(on && pria_voice()==PRIA_CONCERT)?"true":"false",(on && pria_voice()==PRIA_TRIAL)?"true":"false",(on && pria_voice()==PRIA_SMOOTH)?"true":"false",
        (on && (pria_voice()==PRIA_TRIAL || pria_voice()==PRIA_SMOOTH))?pria_relief_milli():0,
        (pria_matches(true) || (!on && pria_matches(false)))?"true":"false",on?pria_gain_milli():1000,
        pria_blocks(),pria_cut_blocks(),pria_max_um(),pria_faults(),
        (unsigned)audio_output_get_underruns(),on?PRIA_DELAY_MS:0,
        on?pria_upper_milli():1000,on?pria_kick_milli():1000,pria_trim_steps());
    for (unsigned band=0;band<3;band++) {
        for (unsigned i=0;i<PRIA_CAUSES;i++) {
            if (used<0 || (size_t)used>=sizeof out) return ESP_FAIL;
            int n=snprintf(out+used,sizeof out-used,"%s%u%s",
                i ? "," : band ? ",[" : "[",pria_cause_blocks(band,i),
                i+1==PRIA_CAUSES ? (band==2 ? "]]}" : "]") : "");
            if (n<0 || (size_t)n>=sizeof out-used) return ESP_FAIL;
            used+=n;
        }
    }
    httpd_resp_set_type(req,"application/json");
    httpd_resp_set_hdr(req,"Cache-Control","no-store");
    return httpd_resp_sendstr(req,out);
}
