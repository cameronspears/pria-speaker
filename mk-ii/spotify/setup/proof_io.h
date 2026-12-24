#include "open_ticket.h"
#include <stdlib.h>
#include <poll.h>
#include <unistd.h>

enum { TICKET=1, BEGIN, STATE };
int main(void);

// The spare supplies the body on stdin without CGI variables. If supplied, the
// method and length must agree. Neither metadata nor a matching size grants access.
enum { BOX = 256, TEXT = 342 };

static int read_request(unsigned char box[BOX]) {
    const char *method = getenv("REQUEST_METHOD"), *alt = getenv("REMOTE_METHOD");
    const char *length = getenv("CONTENT_LENGTH");
    if ((method && strcmp(method, "POST")) || (alt && strcmp(alt, "POST")) ||
        (length && strcmp(length, "342") && strcmp(length, "5"))) return 0;

    unsigned char input[TEXT+2];
    size_t n = 0;
    while (n <= TEXT) {
        struct pollfd fd = {0, POLLIN, 0};
        if (poll(&fd, 1, 500) <= 0) return 0;
        ssize_t r = read(0, input+n, TEXT+1-n);
        if (r < 0) return 0;
        if (!r) break;
        n += (size_t)r;
        if (length && n == (length[0]=='5' ? 5 : TEXT)) break;
    }
    if (length && n != (length[0]=='5' ? 5u : TEXT)) return 0;
    if (n == 5 && !memcmp(input, "BEGIN", 5)) return BEGIN;
    if (n == 5 && !memcmp(input, "STATE", 5)) return STATE;
    if (n != TEXT) return 0;

    // Require canonical unpadded base64url. EVP_DecodeBlock emits two padding bytes.
    for (size_t i = 0; i < TEXT; ++i) {
        unsigned char c = input[i];
        if (c == '-') input[i] = '+';
        else if (c == '_') input[i] = '/';
        else if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                   (c >= '0' && c <= '9'))) return 0;
    }
    if (!strchr("AQgw", input[TEXT-1])) return 0;
    input[TEXT] = input[TEXT+1] = '=';
    unsigned char decoded[BOX+2];
    if (EVP_DecodeBlock(decoded, input, sizeof input) != BOX+2) return 0;
    memcpy(box, decoded, BOX);
    return TICKET;
}

#ifdef __mips__
// O32 dynamic process entry. Use the board's C runtime rather than linking a second libc.
extern void __uClibc_main(int (*fn)(void), int, char **, void *, void *, void *, void *);
void boot(int *args, void *finish) {
    __uClibc_main(main, *args, (char **)(args+1), NULL, NULL, finish, args);
    _exit(1);
}
__asm__(".text\n.globl __start\n__start:\n"
        "move $4,$sp\nmove $5,$2\naddiu $sp,$sp,-32\n"
        "lui $25,%hi(boot)\naddiu $25,$25,%lo(boot)\njr $25\nnop\n");
#endif
