// USB-powered spare only. The card is reusable. Each encrypted request is not.
#include "proof_io.h"
#include "unit.h"
#include <signal.h>
#include <time.h>
#include "channel.h"
#include "link.h"

static size_t decrypt(const struct session *s, unsigned char *box, unsigned char *plain) {
    unsigned char auth[32];
    if (!mac("submit",s,auth)) return 0;
    const unsigned char *der = private_key;
    EVP_PKEY *key = d2i_AutoPrivateKey(NULL,&der,sizeof private_key);
    size_t n = key ? pria_open_ticket(key,box,auth,plain) : 0;
    EVP_PKEY_free(key);
    OPENSSL_cleanse(auth,sizeof auth);
    return n;
}

int main(void) {
    alarm(8);
    unsigned char box[BOX], plain[BOX];
    int type = read_request(box);
    if (!type) {reply(NULL);return 0;}
    int fd = lock_session();
    struct session s;
    if (fd < 0 || !load_session(&s)) {reply(NULL);return 0;}
    if (type==BEGIN || type==STATE) {
        int ok = type==STATE || start(&s);
        close(fd);
        reply(ok ? &s : NULL);
        return 0;
    }
    size_t n = s.stage==OPEN ? decrypt(&s,box,plain) : 0;
    static const unsigned char check[] = "\x01\x01" "check-only";
    int probe = n==sizeof check-1 && !memcmp(plain,check,n);
    if (!n || (!probe && (plain[1]<32 || plain[1]==127)) ||
        !save_session(&s,probe ? CHECKING : SEARCHING)) {
        close(fd);
        OPENSSL_cleanse(plain,sizeof plain);
        reply(NULL);
        return 0;
    }
    close(fd);
    // GoAhead serves our own radio requests. Let it finish the CGI first.
    // A crash consumes this challenge, even when the browser got no reply.
    signal(SIGHUP,SIG_IGN);
    signal(SIGPIPE,SIG_IGN);
    pid_t worker = fork();
    if (worker == 0) {
        alarm(225);
        (void)setsid();
        for (int i=0;i<1024;i++) close(i);
        sleep(SETTLE);
        run_radio(s,plain,n);
        OPENSSL_cleanse(plain,sizeof plain);
        _exit(0);
    }
    OPENSSL_cleanse(plain,sizeof plain);
    if (worker < 0) {
        advance(&s,s.stage,ERROR_STATE);
        reply(NULL);
    } else reply(&s);
    return 0;
}
