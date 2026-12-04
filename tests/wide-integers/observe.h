/* Exact object-byte observations: no wide shift, wide comparison or printf
 * participates in the oracle.  The Python harness knows the target byte order.
 */
#ifndef ACK_WIDE_OBSERVE_H
#define ACK_WIDE_OBSERVE_H
#include <unistd.h>

typedef unsigned long long U64;
typedef long long S64;

static void observe(const char* label, const void* value)
{
    static const char digits[] = "0123456789abcdef";
    const unsigned char* bytes = value;
    const char* end = label;
    char text[18];
    unsigned int i, byte;
    while (*end) end++;
    if (write(1, label, end - label) != end - label) _exit(90);
    text[0] = '=';
    for (i = 0; i < 8; i++)
    {
#ifdef WIDE_BIG_ENDIAN
        byte = bytes[i];
#else
        byte = bytes[7 - i];
#endif
        text[1 + i * 2] = digits[byte >> 4];
        text[2 + i * 2] = digits[byte & 15];
    }
    text[17] = '\n';
    if (write(1, text, sizeof(text)) != sizeof(text)) _exit(90);
}

static void emit_u(const char* label, U64 value) { observe(label, &value); }
static void emit_s(const char* label, S64 value) { observe(label, &value); }

U64 wide_mix(U64 first, unsigned int tag, U64 second);
S64 wide_signed(S64 value);
void wide_live_pointers(void);

#endif
