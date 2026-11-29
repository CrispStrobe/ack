/* Exercise the integer scanf modifiers, including destination boundaries. */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#ifdef NATIVE_SCANF
extern int ack_test_scan(const char *, const char *, ...);
#define SCAN ack_test_scan
#else
#define SCAN sscanf
#endif

int main(void)
{
    struct { char before; int8_t value; char after; } small;
    uint8_t byte;
    int16_t half;
    signed char consumed;
    char pair[2], marker;
#if _EM_LLSIZE == 8
    long long value, count;
    unsigned long long uvalue;
    char many[514];
#endif

    small.before = 'A'; small.value = 0; small.after = 'Z';
    if (SCAN("-128", "%" SCNd8, &small.value) != 1) return 1;
    if (small.value != -128 || small.before != 'A' || small.after != 'Z') return 2;
    if (SCAN("255", "%" SCNu8, &byte) != 1 || byte != 255) return 3;
    if (SCAN("-32768", "%" SCNd16, &half) != 1 || half != (-32767 - 1)) return 4;
    if (SCAN("xy", "%2c%hhn", pair, &consumed) != 1 || consumed != 2) return 5;
    if (pair[0] != 'x' || pair[1] != 'y') return 6;
    if (SCAN("-7Z", "%2hhd%c", &small.value, &marker) != 2) return 7;
    if (small.value != -7 || marker != 'Z' || small.after != 'Z') return 8;
    if (SCAN("+", "%hhd", &small.value) != 0 || small.value != -7) return 9;
#if _EM_LLSIZE == 8
    if (SCAN("-9223372036854775808", "%lld%lln", &value, &count) != 1) return 10;
    if (value != (-9223372036854775807LL - 1) || count != 20) return 11;
    if (SCAN("18446744073709551615", "%llu", &uvalue) != 1) return 12;
    if (uvalue != 18446744073709551615ULL) return 13;
    if (SCAN("0x123456789abcdef0", "%lli", &value) != 1) return 14;
    if (value != 0x123456789abcdef0LL) return 15;
    if (SCAN("18446744073709551615 17", "%*llu %hhu", &byte) != 1 || byte != 17) return 16;
    memset(many, '0', 512);
    many[512] = 'Z'; many[513] = 0;
    if (SCAN(many, "%512llu%lln%c", &uvalue, &count, &marker) != 2) return 17;
    if (uvalue != 0 || count != 512 || marker != 'Z') return 18;
#endif
    puts("ACK integer scanf regressions ok");
    return 0;
}
