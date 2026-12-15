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
#define HOLD 690
#define BIN 30
#define RAMP 34  // Spread gain changes over 65 ms.
#define BINS (1+(HOLD+BIN-1)/BIN)
#define MAKEUP 3.162277660f
#define DAC_GAIN 3.981071706f
#define DEEP 275
#define BASS 77
#define CENTER (DEEP-1)
#define MAX_MM 4.20f
#define MAX_V 18.8f
#define RMS_V 8.6f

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
    float env,allowed,limits[BINS],ramp[RAMP],target;
    float power[WINDOW],sum,energy,mm,v,pcm;
} lane_t;
typedef struct {
    float z[17][2],trim,eq[2],bass_eq[2],makeup,recovery;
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
static atomic_uint atten, upper, kick;
void pria_trim(unsigned steps) {
    atomic_store(&atten,steps>24?24:steps);
}
unsigned pria_trim_steps(void) { return atomic_load(&atten); }
unsigned pria_upper_milli(void) { return atomic_load(&upper); }
unsigned pria_kick_milli(void) { return atomic_load(&kick); }
static atomic_uint generation, active, gain, blocks, cuts, max_um, faults;
static unsigned seen;
void pria_reset(void) { atomic_fetch_add(&generation,1); }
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
static void budget(float *limit,float full,float above,float high,float cap) {
    above=fmaxf(above,high);
    full=fmaxf(full,above);
    if (full*s.makeup<=cap) return;
    float base=cap/full;
    float u=fminf(s.makeup,base+fminf(0.44f*cap,base*(full-high)*.45f)/fmaxf(high,1e-8f));
    float rest=cap-u*high;
    float k=fminf(u,rest/fmaxf(above-high+0.84f*(full-above),1e-8f));
    float d=0.84f*k;
    if (k==u && full>above) d=fminf(k,(rest-k*(above-high))/(full-above));
    if (full==above) d=k;
    if (above==high && full==high) d=k=u;
    limit[0]=fminf(limit[0],fmaxf(0,d));
    limit[1]=fminf(limit[1],fmaxf(0,k));
    limit[2]=fminf(limit[2],u);
}
static inline void observe(lane_t *p,float mm,float v,float pcm) {
    p->mm=fmaxf(p->mm,fabsf(mm));
    p->v=fmaxf(p->v,fabsf(v));
    p->pcm=fmaxf(p->pcm,fabsf(pcm));
    p->energy+=v*v;
}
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
    budget(limit,l[0].mm,l[1].mm,l[2].mm,MAX_MM);
    budget(limit,l[0].v,l[1].v,l[2].v,MAX_V);
    budget(limit,l[0].pcm,l[1].pcm,l[2].pcm,32760.f*DAC_GAIN);
    budget(limit,rms[0],rms[1],rms[2],RMS_V);
    unsigned um=(unsigned)(l[0].mm*1000);
    if (um>atomic_load(&max_um)) atomic_store(&max_um,um);
    if (s.count==BIN) {
        s.bin=(s.bin+1)%BINS;
        s.count=0;
    }
    for (int b=0;b<3;b++) {
        lane_t *p=l+b;
        if (!s.count) p->limits[s.bin]=s.makeup;
        p->limits[s.bin]=fminf(p->limits[s.bin],limit[b]);
        float ceiling=p->allowed+s.recovery;
        for (unsigned i=0;i<BINS;i++)
            if (p->limits[i]<ceiling) ceiling=p->limits[i];
        p->allowed=ceiling;
        p->ramp[s.cursor]=ceiling;
        float sum=0;
        for (unsigned i=0;i<RAMP;i++) sum+=p->ramp[i];
        p->target=sum/RAMP;
        p->mm=p->v=p->energy=p->pcm=0;
    }
    ++s.count;
    s.index=(s.index+1)%WINDOW;
    s.cursor=(s.cursor+1)%RAMP;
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
        // Same EQ, prediction limits, hold, preview and DAC gain in both modes.
        s.makeup=s.voice==PRIA_DYNAMIC ? 2.818382931f : MAKEUP;
        s.recovery=s.voice==PRIA_DYNAMIC ? 0.002200f : 0.001400f;
        for (int b=0;b<3;b++) {
            lane_t *p=s.lane+b;
            p->env=p->allowed=p->target=s.makeup;
            for (unsigned i=0;i<RAMP;i++) p->ramp[i]=s.makeup;
            for (unsigned i=0;i<BINS;i++) p->limits[i]=s.makeup;
        }
        s.trim=target;
        seen=gen;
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
        if (s.voice==PRIA_BALANCED || s.voice==PRIA_DYNAMIC) {
            static const float bass[5]=BASS_TRIM_COEFFS;
            sample=equalize(sample,bass,s.bass_eq);
        }
        if (s.voice!=PRIA_ORIGINAL) {
            static const float presence[5]=PRESENCE_COEFFS;
            sample=equalize(sample,presence,s.eq);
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
