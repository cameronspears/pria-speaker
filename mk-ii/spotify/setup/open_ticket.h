#ifndef PRIA_OPEN_TICKET_H
#define PRIA_OPEN_TICKET_H
#include <string.h>
#include <openssl/evp.h>
#include <openssl/rsa.h>
#include <openssl/crypto.h>

// Caller owns the key and must erase the 256-byte workspace after use.
// On success the first returned-length bytes contain [name length, name, password].
static inline size_t pria_open_ticket(EVP_PKEY *key, const unsigned char box[256],
                                     const unsigned char invite[24], unsigned char out[256]) {
    static const char label[] = "Pria Wi-Fi v1";
    EVP_PKEY_CTX *ctx = NULL;
    void *tag = NULL;
    size_t len = 256;
#if OPENSSL_VERSION_NUMBER >= 0x30000000L
    if (!key || !EVP_PKEY_is_a(key, "RSA") || EVP_PKEY_get_bits(key) != 2048)
#else
    if (!key || EVP_PKEY_id(key) != EVP_PKEY_RSA || EVP_PKEY_bits(key) != 2048)
#endif
        goto fail;
    ctx = EVP_PKEY_CTX_new(key, NULL);
    tag = OPENSSL_memdup(label, sizeof(label)-1);
    if (!ctx || !tag || EVP_PKEY_decrypt_init(ctx) <= 0 ||
        EVP_PKEY_CTX_set_rsa_padding(ctx, RSA_PKCS1_OAEP_PADDING) <= 0 ||
        EVP_PKEY_CTX_set_rsa_oaep_md(ctx, EVP_sha256()) <= 0 ||
        EVP_PKEY_CTX_set_rsa_mgf1_md(ctx, EVP_sha256()) <= 0 ||
        EVP_PKEY_CTX_set0_rsa_oaep_label(ctx, tag, sizeof(label)-1) <= 0)
        goto fail;
    tag = NULL; // OpenSSL now owns the label.
    if (EVP_PKEY_decrypt(ctx, out, &len, box, 256) <= 0 ||
        len < 34 || CRYPTO_memcmp(out, invite, 24) != 0)
        goto fail;
    size_t start = 25u + out[24];
    if (!out[24] || out[24] > 32 || len < start+8 || len > start+63)
        goto fail;
    for (size_t i=25; i<start; i++)
        if (!out[i]) goto fail;
    for (size_t i=start; i<len; i++)
        if (out[i]<32 || out[i]>126) goto fail;
    EVP_PKEY_CTX_free(ctx);
    memmove(out, out+24, len-24);
    OPENSSL_cleanse(out+len-24, 280-len);
    return len-24;
fail:
    OPENSSL_free(tag);
    EVP_PKEY_CTX_free(ctx);
    OPENSSL_cleanse(out, 256);
    return 0;
}
#endif
