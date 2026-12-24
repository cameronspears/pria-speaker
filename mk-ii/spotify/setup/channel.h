// A single outstanding challenge per speaker. All transitions take the same lock.
// No password or ticket ever goes into a file. The A31's /tmp is volatile.
#include <stdint.h>
#include <stdio.h>
#include <fcntl.h>
#include <sys/file.h>
#include <openssl/hmac.h>
#include <openssl/rand.h>

#ifdef __mips__
#define PREFIX "/tmp/pria-receiver-v2"
#else
#define PREFIX "./pria-receiver-v2"
#endif

enum stage {
    IDLE, OPEN, CHECKING, AVAILABLE, SEARCHING, JOINING, JOINED,
    NO_RADIO, NO_MATCH, REJECTED, UNCERTAIN, ERROR_STATE, EXPIRED
};
static const char *const names[] = {
    "IDLE","OPEN","CHECKING","AVAILABLE","SEARCHING","JOINING","JOINED",
    "NO_RADIO","NO_MATCH","REJECTED","UNCERTAIN","ERROR","EXPIRED"
};
struct session {
    uint32_t at, stage;
    char id[49];
};

static void hex(char *dst, const unsigned char *src, size_t n) {
    const char *digits = "0123456789abcdef";
    while (n--) {
        *dst++ = digits[*src >> 4];
        *dst++ = digits[*src++ & 15];
    }
    *dst = 0;
}

static uint32_t uptime_s(void) {
#ifdef __mips__
    // The system clock can change when the speaker joins a router.
    char buf[40] = {0};
    int fd = open("/proc/uptime", O_RDONLY);
    if (fd < 0) return 0;
    ssize_t n = read(fd, buf, sizeof buf - 1);
    close(fd);
    if (n <= 0) return 0;
    return (uint32_t)strtoul(buf, NULL, 10);
#else
    struct timespec t;
    return clock_gettime(CLOCK_MONOTONIC, &t) == 0 ? (uint32_t)t.tv_sec : 0;
#endif
}

static int lock_session(void) {
    int fd = open(PREFIX ".lock", O_CREAT|O_RDWR|O_NOFOLLOW, 0600);
    if (fd >= 0 && !flock(fd, LOCK_EX)) return fd;
    if (fd >= 0) close(fd);
    return -1;
}

static int load_session(struct session *s) {
    memset(s, 0, sizeof *s);
    int fd = open(PREFIX ".state", O_CREAT|O_RDONLY|O_NOFOLLOW, 0600);
    if (fd < 0) return 0;
    ssize_t n = read(fd, s, sizeof *s);
    close(fd);
    if (!n) return 1;
    if (n != sizeof *s || !s->at || !s->stage || s->stage > EXPIRED ||
        s->id[48] || strspn(s->id,"0123456789abcdef") != 48) return 0;
    uint32_t now = uptime_s();
    if (!now) return 0;
    if (now < s->at || now - s->at >= 300) s->stage = EXPIRED;
    return 1;
}

static int save_session(struct session *s, enum stage stage) {
    s->stage = stage;
    s->at = uptime_s();
    if (!s->at) return 0;
    int fd = open(PREFIX ".next", O_CREAT|O_WRONLY|O_TRUNC|O_NOFOLLOW, 0600);
    if (fd < 0) return 0;
    ssize_t n = write(fd, s, sizeof *s);
    int ok = !close(fd) && n == sizeof *s;
    return ok && !rename(PREFIX ".next", PREFIX ".state");
}

static int busy(unsigned stage) {
    return stage == CHECKING || stage == SEARCHING || stage == JOINING;
}

static int start(struct session *s) {
    if (s->stage == OPEN || busy(s->stage)) return 1;
    unsigned char random[24];
    if (RAND_bytes(random,sizeof random) != 1) return 0;
    hex(s->id,random,sizeof random);
    return save_session(s,OPEN);
}

// Used by the child. A late worker must never act for a different session.
static int advance(const struct session *mine, enum stage from, enum stage to) {
    int lock = lock_session();
    if (lock < 0) return 0;
    struct session s;
    int ok = load_session(&s) && s.stage == (unsigned)from &&
             !strcmp(s.id,mine->id) && save_session(&s,to);
    close(lock);
    return ok;
}

static int mac(const char *purpose, const struct session *s, unsigned char out[32]) {
    char message[112];
    int n = snprintf(message,sizeof message,"Pria 2 %s %s",purpose,s->id);
    unsigned int size = 0;
    return n > 0 && (size_t)n < sizeof message &&
        HMAC(EVP_sha256(),card_key,sizeof card_key,(unsigned char *)message,n,out,&size)
        && size == 32;
}

static void reply(const struct session *s) {
    char response[250], tag[65];
    unsigned char auth[32];
    const char *header = "Content-Type: text/plain\r\nCache-Control: no-store\r\n\r\n";
    if (!s || !s->stage || !mac(names[s->stage],s,auth)) {
        snprintf(response,sizeof response,"%sNO\n",header);
    } else {
        hex(tag,auth,sizeof auth);
        snprintf(response,sizeof response,"%s%s %s %s\n",header,names[s->stage],s->id,tag);
    }
    (void)write(1,response,strlen(response));
}
