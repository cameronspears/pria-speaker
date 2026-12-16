"""Replay one late packet through the receiver's real scheduler and timeline."""
import subprocess
import sys
import tempfile
from pathlib import Path

audio = Path(sys.argv[1]).resolve() / 'main/audio'
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path/'freertos').mkdir()
    for header in ('esp_err','esp_timer','esp_heap_caps','esp_log','freertos/FreeRTOS',
                   'freertos/portmacro','freertos/semphr','freertos/task'):
        (path/(header+'.h')).touch()
    (path/'test.c').write_text(r"""
#include <assert.h>
#include <stdio.h>
#include <math.h>
typedef int esp_err_t, portMUX_TYPE, SemaphoreHandle_t, TickType_t;
enum { ESP_OK, ESP_ERR_INVALID_ARG, ESP_ERR_NO_MEM };
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(x)
#define portEXIT_CRITICAL(x)
#define ESP_LOGW(tag,...) ((void)tag)
#define xSemaphoreCreateBinary() 1
#define xSemaphoreTake(s,t) 1
#define pdMS_TO_TICKS(t) (t)
#define pdTRUE 1
#define xSemaphoreGive(s)
#define vSemaphoreDelete(s)
#define vTaskDelay(n)
#define esp_timer_get_time() 1
#include "audio_timeline.c"
#include "audio_scheduler.c"

bool audio_clock_map_network_to_rtp(const audio_clock_map_t *m,int64_t ns,uint32_t *rtp) {
    *rtp=m->anchor_rtp+(uint32_t)llround((ns-m->anchor_network_ns)*44100./1e9);
    return true;
}
#undef assert
#define assert(x) do { if(!(x)) {fprintf(stderr,"failed line %d %s\n",__LINE__,#x);exit(1);} } while(0)
enum { N=352, SLOTS=558, AHEAD=225 };
static audio_timeline_t t;
static bool put(uint32_t rtp) {
    audio_timeline_reservation_t res;
    int16_t *pcm;
    if (!audio_timeline_reserve(&t,1,rtp,&res,&pcm)) return false;
    assert(!res.duplicate);
    for(int i=0;i<2*N;i++) pcm[i]=123;
    return audio_timeline_commit(&t,&res);
}
static int run(uint32_t base,int late) {
    assert(audio_timeline_init(&t,SLOTS,N)==ESP_OK);
    audio_clock_map_t map={.valid=true,.sample_rate=44100,.anchor_rtp=base,.anchor_network_ns=1000000000};
    audio_scheduler_t s;
    audio_scheduler_init(&s,44100/4,0);
    audio_scheduler_begin_epoch(&s,1,1);
    for(int j=0;j<AHEAD;j++) if(j!=late) assert(put(base+j*N));
    assert(!put(base+SLOTS*N)); // An unread slot must stay protected.
    int rejected=0, gaps=0;
    int16_t out[2*N];
    for(int j=0;j<100*SLOTS+100;j++){
        size_t missing=0;
        int64_t ns=1000000000LL+(int64_t)j*N*1000000000LL/44100;
        assert(audio_scheduler_render(&s,&t,&map,ns,out,N,2,&missing)==N);
        assert(s.state==AUDIO_SCHED_PLAYING);
        if(missing) gaps++;
        else assert(out[0]==123);
        if(j==late) (void)put(base+j*N);
        if(!put(base+(j+AHEAD)*N)) rejected++;
    }
    printf("base=%u late=%d rejected=%d gaps=%d\n",base,late,rejected,gaps);
    audio_timeline_deinit(&t);
    return rejected || gaps!=(late>=0);
}
int main(void) {
    int errors=run(5000,-1);
    errors+=run(5000,80);
    errors+=run(UINT32_MAX-200*N,80);
    return errors;
}
""")
    subprocess.run(['cc','-std=gnu11','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',
                    '-I',str(path),'-I',str(audio),str(path/'test.c'),'-o',str(path/'test')],check=True)
    sys.exit(subprocess.call([str(path/'test')]))
