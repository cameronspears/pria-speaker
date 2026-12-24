// Talk only to this board's built-in web API. Never place Wi-Fi details in a URL.
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <strings.h>

// json-c 0.12 on the A31. These functions are also available on the Mac.
typedef struct json_object json;
extern json *json_tokener_parse(const char *);
extern int json_object_object_get_ex(const json *, const char *, json **);
extern int json_object_get_type(const json *);
extern const char *json_object_get_string(json *);
extern int json_object_get_string_len(const json *);
extern int json_object_put(json *);
extern size_t json_object_array_length(const json *);
extern json *json_object_array_get_idx(const json *, size_t);
enum { JSON_ARRAY=5, JSON_STRING=6 };

#ifdef __mips__
#define RADIO_PORT 80
#define SETTLE 1
#else
#ifndef RADIO_PORT
#error Use a local test server on an unprivileged port
#endif
#define SETTLE 0
#endif

static int send_all(int sock, const char *bytes, size_t n) {
    while (n) {
        ssize_t sent = send(sock,bytes,n,0);
        if (sent <= 0) return 0;
        bytes += sent;
        n -= (size_t)sent;
    }
    return 1;
}

static char buffer[34816];

static char *request(const char *query, const char *body) {
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(RADIO_PORT);
    char header[384];
    int n = body ? snprintf(header,sizeof header,
        "POST /httpapi.asp HTTP/1.0\r\nHost: 127.0.0.1\r\nConnection: close\r\n"
        "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: %u\r\n\r\n",
        (unsigned)strlen(body)) :
        snprintf(header,sizeof header,
        "GET /httpapi.asp?command=%s HTTP/1.0\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n",query);
    if (n <= 0 || (size_t)n >= sizeof header) return NULL;
    int sock = socket(AF_INET,SOCK_STREAM,0);
    if (sock < 0) return NULL;
    size_t len = 0;
    char *result = NULL;
    if (connect(sock,(struct sockaddr *)&addr,sizeof addr) ||
        !send_all(sock,header,(size_t)n) || (body && !send_all(sock,body,strlen(body)))) goto done;
    while (len < sizeof buffer - 1) {
        struct pollfd p = {sock,POLLIN,0};
        if (poll(&p,1,10500) <= 0) goto done;
        ssize_t got = recv(sock,buffer+len,sizeof buffer-1-len,0);
        if (got < 0) goto done;
        if (!got) break;
        len += (size_t)got;
    }
    if (len < 16 || len == sizeof buffer-1 || memchr(buffer,0,len)) goto done;
    buffer[len] = 0;
    if (strncmp(buffer,"HTTP/1.0 200 ",13) && strncmp(buffer,"HTTP/1.1 200 ",13)) goto done;
    char *end = strstr(buffer,"\r\n\r\n");
    if (!end || end - buffer > 2048) goto done;
    result = end+4;
done:
    close(sock);
    return result;
}

static json *get_data(const char *query) {
    char *response = request(query,NULL);
    return response ? json_tokener_parse(response) : NULL;
}

static json *item(json *parent, const char *key) {
    json *value = NULL;
    return parent && json_object_object_get_ex(parent,key,&value) ? value : NULL;
}

static const char *field(json *data, const char *key) {
    json *v = item(data,key);
    if (!v || json_object_get_type(v) != JSON_STRING) return "";
    const char *s = json_object_get_string(v);
    return s && strlen(s) == (size_t)json_object_get_string_len(v) ? s : "";
}

static int expected(json *d) {
    const char *lan = field(d,"eth2");
    return !strcasecmp(field(d,"MAC"),unit_mac) &&
        !strcmp(field(d,"firmware"),"4.6.415145") &&
        item(d,"eth2") && (!*lan || !strcmp(lan,"0.0.0.0"));
}

static int connected(const char *target) {
    char *s = request("wlanGetConnectState",NULL);
    if (!s) return 0;
    s[strcspn(s,"\r\n")] = 0;
    if (!strcmp(s,"PAIRFAIL")) return -1;
    if (strcmp(s,"OK")) return 0;
    json *d = get_data("getStatusEx");
    if (!d) return 0;
    const char *ip = field(d,"apcli0"), *bssid = field(d,"BSSID");
    int ok = expected(d) && !strcasecmp(field(d,"essid"),target) &&
        *ip && strcmp(ip,"0.0.0.0") && strlen(bssid)==17 && strcmp(bssid,"00:00:00:00:00:00");
    json_object_put(d);
    return ok;
}

// Only structured, exact personal WPA2/AES matches can produce a join.
static int scan(const char *target, unsigned *channel, unsigned *extension) {
    json *d = get_data("wlanGetApListEx");
    json *list = item(d,"aplist");
    int matched = -1, best = -1;
    if (list && json_object_get_type(list) == JSON_ARRAY && json_object_array_length(list) <= 256) {
        matched = 0;
        for (size_t i=0; i<json_object_array_length(list); ++i) {
            json *row = json_object_array_get_idx(list,i);
            if (strcasecmp(field(row,"ssid"),target) || strcmp(field(row,"auth"),"WPA2PSK") ||
                strcmp(field(row,"encry"),"AES")) continue;
            const char *ch = field(row,"channel"), *ext = field(row,"extch");
            if (!*ch || strlen(ch)>2 || *ch=='0' || strspn(ch,"0123456789")!=strlen(ch) ||
                strlen(ext)!=1 || *ext<'0' || *ext>'3') continue;
            unsigned value = (unsigned)strtoul(ch,NULL,10);
            if (value > 12) continue;
            // Mesh radios share a name. The A31 can return them out of order.
            // Match the phone's 0..100 scale and keep the first on a tie.
            const char *rssi = field(row,"rssi");
            int signal = -1;
            if (*rssi && strlen(rssi) <= 2 && strspn(rssi,"0123456789")==strlen(rssi))
                signal = (int)strtoul(rssi,NULL,10);
            else if (!strcmp(rssi,"100")) signal = 100;
            if (matched && signal <= best) continue;
            best = signal;
            *channel = value;
            *extension = (unsigned)(*ext-'0');
            matched = 1;
            if (best == 100) break;
        }
    }
    if (d) json_object_put(d);
    return matched;
}

static void run_radio(struct session s, unsigned char *plain, size_t length) {
    int probe = s.stage == CHECKING;
    char target[65];
    hex(target,plain+1,plain[0]);
    json *info = get_data("getStatusEx");
    int ok = expected(info);
    if (ok && probe) {
        const char *current = field(info,"essid");
        if (!*current || strlen(current)>64) ok = 0;
        else strcpy(target,current);
    } else if (ok) {
        char own[65];
        const char *ssid = field(info,"ssid");
        if (!*ssid || strlen(ssid)>32) ok=0;
        else {
            hex(own,(const unsigned char *)ssid,strlen(ssid));
            if (!strcmp(target,own) || !strcasecmp(target,field(info,"essid"))) ok=0;
        }
    }
    if (info) json_object_put(info);
    if (!ok) {
        advance(&s,s.stage,NO_RADIO);
        return;
    }
    unsigned ch=0, ext=0;
    int found = -1;
    // The owner picked a visible router. One retry covers a missed scan.
    // The old iPhone bench test waited for a hotspot to be turned on, which
    // could keep the radio searching past the phone's two-minute timeout.
    for (int i=0;i<(probe ? 1 : 2);i++) {
        if (i) sleep(SETTLE);
        found = scan(target,&ch,&ext);
        if (uptime_s()-s.at >= 30) {
            found = -1;
            break;
        }
        if (found == 1) break;
    }
    if (found!=1 || probe) {
        advance(&s,s.stage,found == 1 ? AVAILABLE : found < 0 ? NO_RADIO : NO_MATCH);
        return;
    }
    // Persist the claimed transition before the only password-bearing operation.
    if (!advance(&s,SEARCHING,JOINING)) return;
    char pass[127], body[320];
    hex(pass,plain+1+plain[0],length-1-plain[0]);
    OPENSSL_cleanse(plain,BOX);
    int n = snprintf(body,sizeof body,"command=wlanConnectApEx:ssid=%s:ch=%u:auth=WPA2PSK:encry=AES:pwd=%s:chext=%u",
                     target,ch,pass,ext);
    OPENSSL_cleanse(pass,sizeof pass);
    if (n>0 && (size_t)n<sizeof body) (void)request(NULL,body);
    OPENSSL_cleanse(body,sizeof body);
    // The radio can drop its HTTP reply while changing networks. Never retransmit.
    int consecutive=0;
    // Allow time for both status requests and the phone's last poll.
    for (int i=0;i<35 && uptime_s()-s.at < 75;i++) {
        sleep(SETTLE);
        int state = connected(target);
        if (state<0) {advance(&s,JOINING,REJECTED);return;}
        consecutive = state ? consecutive+1 : 0;
        if (consecutive==2) {advance(&s,JOINING,JOINED);return;}
    }
    advance(&s,JOINING,UNCERTAIN);
}
