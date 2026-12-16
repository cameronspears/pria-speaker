// SPDX-License-Identifier: GPL-3.0-or-later
#include "pria.h"
#include "pria_model.h"
#include <math.h>
#include <stdatomic.h>
#include <string.h>

// Audio thread owns the delay, predictor and envelope. No allocation in render.
// Reserve 2 dB of digital headroom for the complementary split. The DAC
// carries 12 dB and the PCM branch delivers at most 10 dB net. The first
// 12 dB of user attenuation precedes the prediction and the audio delay.
#define STEP 84
#define WINDOW 84
#define HOLD 180
#define BIN 30
#define RAMP 34
#define DYNAMIC_RAMP 48
#define CONCERT_BIN 14
#define CONCERT_BINS 7
#define CONCERT_LAG 19
#define DYNAMIC_BINS 5  // 4 complete bins cover at least 229 ms of the 200 ms preview.
#define BINS (1+(HOLD+BIN-1)/BIN)
#define MAKEUP 3.162277660f
#define DAC_GAIN 3.981071706f
#define DEEP 275
#define BASS 77
#define CENTER (DEEP-1)
// Reserve margin for the band split and the bare 3.17 L enclosure.
#define MAX_MM 3.93f
#define MAX_V 17.9f
#define RMS_V 8.46f

// Symmetric triangular FIRs share a center. Store the two running sums
// and rebase at each wrap to prevent cancellation drift.
typedef struct {
    float raw[DEEP],slow[DEEP],fast[BASS],a,b,c,d;
    unsigned i,j;
} split_t;
typedef struct { float full,above,high; } bands_t;
static inline float push(float *buf,unsigned i,float x,float sum,unsigned len) {
    sum+=x-buf[i];
    buf[i]=x;
    if (!i) {
        sum=0;
        for (unsigned k=0;k<len;k++) sum+=buf[k];
    }
    return sum;
}
static inline bands_t split(split_t *p,float x) {
    unsigned i=p->i,j=p->j;
    unsigned start=(i+BASS)%DEEP;
    // Fast box ends DEEP-BASS samples earlier than the slow box.
    float fast=p->raw[start];
    p->c+=fast-p->raw[i];
    p->a=push(p->raw,i,x,p->a,DEEP);
    if (!j) {
        p->c=0;
        for (unsigned k=1;k<=BASS;k++) p->c+=p->raw[(i+k)%DEEP];
    }
    p->d=push(p->fast,j,p->c,p->d,BASS);
    p->b=push(p->slow,i,p->a,p->b,DEEP);
    p->i=(i+1)%DEEP;
    p->j=(j+1)%BASS;
    float dry=p->raw[p->i];
    return (bands_t){dry,dry-p->b*(1.f/(DEEP*DEEP)),dry-p->d*(1.f/(BASS*BASS))};
}
typedef struct {
    float env,allowed,limits[BINS],ramp[DYNAMIC_RAMP],target;
    uint8_t cause[BINS];
    float power[WINDOW],sum,energy,mm,v,pcm;
} lane_t;
typedef struct {
    float z[17][2],trim,eq[2],bass_eq[2],body_eq[2],makeup,recovery;
    float load,relief,relief_eq[2];
    float bass_peak,bass_mix,smooth_eq[2];
    pria_voice_t voice;
    unsigned rd,phase,index,bin,count,cursor;
    lane_t lane[3];
    split_t audio, voltage, motion;
    float trim_delay[DEEP];
} state_t;

static state_t s;
#ifdef ESP_PLATFORM
#include "esp_attr.h"
EXT_RAM_BSS_ATTR
#endif
static struct { bands_t audio; float trim; } ring[PRIA_DELAY-CENTER];
static atomic_uint atten, upper, kick, relief_milli;
void pria_trim(unsigned steps) {
    atomic_store(&atten,steps>24?24:steps);
}
unsigned pria_trim_steps(void) { return atomic_load(&atten); }
unsigned pria_upper_milli(void) { return atomic_load(&upper); }
unsigned pria_kick_milli(void) { return atomic_load(&kick); }
static atomic_uint generation, active, gain, blocks, cuts, max_um, faults;
// Monotonic since boot, including across audio resets. Subtract snapshots.
static atomic_uint counts[3][PRIA_CAUSES];
unsigned pria_cause_blocks(unsigned band, unsigned cause) {
    if (band>=3 || cause>=PRIA_CAUSES) return 0;
    return atomic_load_explicit(&counts[band][cause],memory_order_relaxed);
}
static unsigned seen;
void pria_reset(void) { atomic_fetch_add(&generation,1); }
static inline bool concert_voice(pria_voice_t v) { return v==PRIA_CONCERT || v==PRIA_TRIAL || v==PRIA_SMOOTH; }
static inline bool dynamic_voice(pria_voice_t v) { return v==PRIA_DYNAMIC || v==PRIA_CLARITY || concert_voice(v); }
static atomic_uint voice_mode=PRIA_CUT;
pria_voice_t pria_voice(void) { return (pria_voice_t)atomic_load(&voice_mode); }
bool pria_presence_active(void) { return pria_voice()!=PRIA_ORIGINAL; }
void pria_set_voice(pria_voice_t voice) {
    atomic_store(&voice_mode,voice);
    pria_reset();
}
void pria_presence(bool cut) { pria_set_voice(cut ? PRIA_CUT : PRIA_ORIGINAL); }

static inline float equalize(float x, const float c[5], float z[2]) {
    float y=c[0]*x+z[0];
    z[0]=c[1]*x+c[3]*y+z[1];
    z[1]=c[2]*x+c[4]*y;
    return y;
}
bool pria_enabled(void) { return atomic_load(&active)!=0; }
void pria_enable(bool on) {
    pria_reset();
    atomic_store(&active,on);
}
unsigned pria_relief_milli(void) { return atomic_load(&relief_milli); }
unsigned pria_gain_milli(void) { return atomic_load(&gain); }
unsigned pria_blocks(void) { return atomic_load(&blocks); }
unsigned pria_cut_blocks(void) { return atomic_load(&cuts); }
unsigned pria_max_um(void) { return atomic_load(&max_um); }
unsigned pria_faults(void) { return atomic_load(&faults); }

static inline float stage(int i,float x) {
    const float *c=predictor[i];
    float *z=s.z[i];
    float y=x*c[0]+z[0];
    z[0]=x*c[1]+y*c[3]+z[1];
    z[1]=x*c[2]+y*c[4];
    return y;
}
// For gains d <= k <= u, the output is d*full + (k-d)*above
// + (u-k)*high. Bound each term by its peak or RMS. Monotone
// bounds make later reductions in any lane safe under this model.
static void budget(float *limit,uint8_t *owner,pria_cause_t cause,float full,float above,float high,float cap) {
    above=fmaxf(above,high);
    full=fmaxf(full,above);
    if (full*s.makeup<=cap) return;
    float base=cap/full;
    float u=fminf(s.makeup,base+fminf(0.44f*cap,base*(full-high)*.45f)/fmaxf(high,1e-8f));
    float rest=cap-u*high;
    // Reallocate travel gradually. Keep the original split for electrical limits.
    float share=0.84f;
    if (dynamic_voice(s.voice) && cause==PRIA_TRAVEL)
        share-=0.26f*fminf(1.f,full*s.makeup/cap-1.f);
    float k=fminf(u,rest/fmaxf(above-high+share*(full-above),1e-8f));
    float d=share*k;
    if (k==u && full>above) d=fminf(k,(rest-k*(above-high))/(full-above));
    if (full==above) d=k;
    if (above==high && full==high) d=k=u;
    float candidate[3]={fmaxf(0,d),fmaxf(0,k),u};
    for (int b=0;b<3;b++) {
        if (candidate[b]<limit[b]) owner[b]=cause;
        limit[b]=fminf(limit[b],candidate[b]);
    }
}
static inline void observe(lane_t *p,float mm,float v,float pcm) {
    p->mm=fmaxf(p->mm,fabsf(mm));
    p->v=fmaxf(p->v,fabsf(v));
    p->pcm=fmaxf(p->pcm,fabsf(pcm));
    p->energy+=v*v;
}
_Static_assert(CONCERT_BINS<=BINS && CONCERT_LAG<DYNAMIC_RAMP, "Concert buffer size");
// The earliest expiry must cover the preview even at a bin boundary.
// The splitter already delays its output by CENTER samples.
_Static_assert(((CONCERT_BINS-1)*CONCERT_BIN+CONCERT_LAG)*STEP >= PRIA_DELAY-CENTER,
               "Concert hold shorter than preview");
static void envelope(void) {
    lane_t *l=s.lane;
    float limit[3]={s.makeup,s.makeup,s.makeup},rms[3];
    for (int b=0;b<3;b++) {
        lane_t *p=l+b;
        p->sum+=p->energy-p->power[s.index];
        p->power[s.index]=p->energy;
        if (!s.index) {
            p->sum=0;
            for (int i=0;i<WINDOW;i++) p->sum+=p->power[i];
        }
        rms[b]=sqrtf(fmaxf(0,p->sum)/(STEP*WINDOW));
    }
    uint8_t owner[3]={0};
    budget(limit,owner,PRIA_TRAVEL,l[0].mm,l[1].mm,l[2].mm,s.voice==PRIA_SMOOTH ? 3.60f : MAX_MM);
    budget(limit,owner,PRIA_PEAK,l[0].v,l[1].v,l[2].v,MAX_V);
    budget(limit,owner,PRIA_PCM,l[0].pcm,l[1].pcm,l[2].pcm,32760.f*DAC_GAIN);
    const bool dynamic=dynamic_voice(s.voice);
    // Fade in the reserve over the last 8 dB of the volume control.
    const bool concert=concert_voice(s.voice);
    float reserve=concert ? fminf(1.f,fmaxf(0.f,(s.trim-0.4f)/0.6f)) : 0.f;
    float recovery=s.recovery+0.0120f*reserve;
    unsigned bin_size=concert ? CONCERT_BIN : BIN;
    unsigned bins=concert ? CONCERT_BINS : dynamic ? DYNAMIC_BINS : BINS;
    unsigned ramp=dynamic ? DYNAMIC_RAMP : RAMP;
    // A longer gain transition needs a little more sustained voltage margin.
    budget(limit,owner,PRIA_RMS,rms[0],rms[1],rms[2],dynamic ? 8.30f : RMS_V);
    unsigned um=(unsigned)(l[0].mm*1000);
    // Peak of the modeled bass demand. Decay over 600 ms at 525 blocks/s.
    if (s.voice==PRIA_SMOOTH)
        s.bass_peak=fmaxf(s.bass_peak*.99683f,l[0].mm*s.makeup);
    if (um>atomic_load(&max_um)) atomic_store(&max_um,um);
    if (s.count==bin_size) {
        s.bin=(s.bin+1)%bins;
        s.count=0;
    }
    for (int b=0;b<3;b++) {
        lane_t *p=l+b;
        if (!s.count) p->limits[s.bin]=s.makeup;
        if (limit[b]<p->limits[s.bin]) p->cause[s.bin]=owner[b];
        p->limits[s.bin]=fminf(p->limits[s.bin],limit[b]);
        // Limit recovery in proportion to the current gain after a deep cut.
        float step=concert ? fminf(recovery,fmaxf(p->allowed,0.1f)*.013f) : recovery;
        float ceiling=p->allowed+step;
        // Attribute the binding ceiling, including held minima, before smoothing.
        unsigned cause=PRIA_RELEASE;
        for (unsigned i=0;i<bins;i++) {
            if (p->limits[i]<ceiling) {
                ceiling=p->limits[i];
                cause=p->cause[i];
            }
        }
        if (ceiling>=s.makeup) cause=PRIA_FREE;
        atomic_fetch_add_explicit(&counts[b][cause],1,memory_order_relaxed);
        p->allowed=ceiling;
        // Estimate how often the deep lane falls below Concert's reserve
        // over about one second. Count before the intentional gain cap.
        if (b==0 && (s.voice==PRIA_TRIAL || s.voice==PRIA_SMOOTH)) {
            s.load+=((ceiling<1.95f ? 1.f : 0.f)-s.load)*.0019f;
            atomic_store(&relief_milli,(unsigned)(s.relief*1000+.5f));
        }
        // Cap only the deepest band after protection. Keep the original
        // detector state so the counters still describe physical limits.
        if (b==0 && reserve>0.f)
            ceiling=fminf(ceiling,s.makeup-(s.makeup-1.95f)*reserve);
        p->ramp[s.cursor]=ceiling;
        float sum=0;
        if (concert) {
            // Average the oldest 29 decisions in the existing 48-slot buffer.
            unsigned j=s.cursor;
            for (unsigned i=0;i<DYNAMIC_RAMP-CONCERT_LAG;i++) {
                if (++j==DYNAMIC_RAMP) j=0;
                sum+=p->ramp[j];
            }
            p->target=sum/(DYNAMIC_RAMP-CONCERT_LAG);
        } else {
            for (unsigned i=0;i<ramp;i++) sum+=p->ramp[i];
            p->target=sum/ramp;
        }
        p->mm=p->v=p->energy=p->pcm=0;
    }
    ++s.count;
    s.index=(s.index+1)%WINDOW;
    s.cursor=(s.cursor+1)%ramp;
    atomic_fetch_add(&blocks,1);
    if (l[0].env<s.makeup*.988f) atomic_fetch_add(&cuts,1);
    atomic_store(&upper,(unsigned)(l[2].env*1000+.5f));
    atomic_store(&kick,(unsigned)(l[1].env*1000+.5f));
    atomic_store(&gain,(unsigned)(l[0].env*1000+.5f));
}

void pria_process(int16_t *pcm,size_t frames,uint32_t rate) {
    if (!pria_enabled()) return;
    float target=powf(10.0f,-0.025f*pria_trim_steps());
    unsigned gen=atomic_load(&generation);
    if (gen!=seen) {
        memset(&s,0,sizeof s);
        memset(ring,0,sizeof ring);
        s.voice=pria_voice();
        // Shared preview, EQ and DAC gain.
        s.makeup=dynamic_voice(s.voice) ? 2.818382931f : MAKEUP;
        s.recovery=dynamic_voice(s.voice) ? 0.004400f : 0.001400f;
        for (int b=0;b<3;b++) {
            lane_t *p=s.lane+b;
            p->env=p->allowed=p->target=s.makeup;
            for (unsigned i=0;i<DYNAMIC_RAMP;i++) p->ramp[i]=s.makeup;
            for (unsigned i=0;i<BINS;i++) p->limits[i]=s.makeup;
        }
        s.trim=target;
        seen=gen;
        atomic_store(&relief_milli,0);
        atomic_store(&max_um,0);
        atomic_store(&blocks,0);
        atomic_store(&cuts,0);
    }
    if (rate!=44100) {
        // No valid displacement model. Cancel the boost and flush history.
        for (size_t i=0;i<frames*2;i++) pcm[i]=(int16_t)roundf(pcm[i]*target/DAC_GAIN);
        atomic_fetch_add(&faults,1);
        pria_reset();
        return;
    }
    for (size_t i=0;i<frames;i++) {
        int16_t x=pcm[2*i];
        if (x!=pcm[2*i+1]) {
            memset(pcm+2*i,0,(frames-i)*2*sizeof(*pcm));
            atomic_fetch_add(&faults,1);
            pria_reset();
            return;
        }
        s.trim+=(target-s.trim)*0.001100f;
        float sample=x*s.trim;
        // Shared mono EQ precedes both prediction and the driver split.
        if (s.voice==PRIA_BALANCED || dynamic_voice(s.voice)) {
            static const float bass[5]=BASS_TRIM_COEFFS;
            sample=equalize(sample,bass,s.bass_eq);
        }
        if (s.voice==PRIA_CLARITY || concert_voice(s.voice)) {
            static const float body[5]=CLARITY_BODY;
            static const float presence[5]=CLARITY_PRESENCE;
            sample=equalize(sample,body,s.body_eq);
            sample=equalize(sample,presence,s.eq);
        } else if (s.voice!=PRIA_ORIGINAL) {
            static const float presence[5]=PRESENCE_COEFFS;
            sample=equalize(sample,presence,s.eq);
        }
        // Keep the filter warm. Mix it in only under sustained limiting,
        // upstream of all three protection estimates.
        if (s.voice==PRIA_SMOOTH) {
            static const float bass[5]=SMOOTH_BASS;
            float filtered=equalize(sample,bass,s.smooth_eq);
            float aim=fminf(1.f,fmaxf(0.f,(s.bass_peak-.8f)*1.25f));
            // Ease in over 150 ms so a single kick keeps its attack.
            s.bass_mix+=(aim-s.bass_mix)*.000151f;
            sample+=(filtered-sample)*s.bass_mix;
        }
        if (s.voice==PRIA_TRIAL || s.voice==PRIA_SMOOTH) {
            static const float relief[5]=TRIAL_RELIEF;
            float filtered=equalize(sample,relief,s.relief_eq);
            float aim=fminf(1.f,fmaxf(0.f,(s.load-.48f)*3.f));
            s.relief+=(aim-s.relief)*.00045f;
            sample+=(filtered-sample)*s.relief;
        }
        float v=sample*(22.8f/32768.0f);
        for (int j=0;j<15;++j) v=stage(j,v);
        float mm=stage(16,stage(15,v));
        if (!(fabsf(mm)<100 && fabsf(v)<200)) {
            memset(pcm+2*i,0,(frames-i)*2*sizeof(*pcm));
            atomic_fetch_add(&faults,1);
            pria_reset();
            return;
        }
        s.trim_delay[s.audio.i]=s.trim;
        bands_t a=split(&s.audio,sample),m=split(&s.motion,mm),w=split(&s.voltage,v);
        lane_t *l=s.lane;
        observe(l,m.full,w.full,a.full);
        observe(l+1,m.above,w.above,a.above);
        observe(l+2,m.high,w.high,a.high);
        if (++s.phase==STEP) { envelope(); s.phase=0; }
        for (int b=0;b<3;b++) l[b].env+=(l[b].target-l[b].env)*.004f;
        bands_t q=ring[s.rd].audio;
        float y=(q.full*l[0].env+q.above*(l[1].env-l[0].env)
                 +q.high*(l[2].env-l[1].env))/DAC_GAIN;
        if (ring[s.rd].trim>s.trim) y*=s.trim/ring[s.rd].trim;
        ring[s.rd].audio=a;
        ring[s.rd].trim=s.trim_delay[s.audio.i];
        if (++s.rd==PRIA_DELAY-CENTER) s.rd=0;
        if (!(fabsf(y)<=32767.5f)) {
            atomic_fetch_add(&faults,1);
            y=fmaxf(-32767.f,fminf(32767.f,y));
        }
        pcm[2*i]=pcm[2*i+1]=(int16_t)(int)(y+(y>=0?.5f:-.5f));
    }
}
