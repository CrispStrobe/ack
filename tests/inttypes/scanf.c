/* Exercise the integer scanf modifiers, including destination boundaries. */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#ifdef NATIVE_SCANF
extern int ack_test_scan(const char *, const char *, ...);
extern int ack_test_fscan(FILE *, const char *, ...);
#define SCAN ack_test_scan
#define FSCAN ack_test_fscan
#else
#define SCAN sscanf
#define FSCAN fscanf
#endif

static int byte_fields(void)
{
    char field[3], marker;
    int count;

    if (SCAN("\200\377Z", "%[\200\377]%n%c", field, &count, &marker) != 2 ||
        strcmp(field, "\200\377") != 0 || count != 2 || marker != 'Z') return 0;
    if (SCAN("\200\201Z", "%2[\177-\201]%n%c", field, &count, &marker) != 2 ||
        strcmp(field, "\200\201") != 0 || count != 2 || marker != 'Z') return 0;
    if (SCAN("A\377Z", "%[^\377]%n%c", field, &count, &marker) != 2 ||
        strcmp(field, "A") != 0 || count != 1 || (unsigned char)marker != 0xff) return 0;
    if (SCAN("]-Z", "%[]-]%n%c", field, &count, &marker) != 2 ||
        strcmp(field, "]-") != 0 || count != 2 || marker != 'Z') return 0;
    if (SCAN("\377Z", "\377%n%c", &count, &marker) != 1 || count != 1 || marker != 'Z') return 0;
    return 1;
}

static int wide_character_fields(void)
{
    const char* name = "ack-scanf-character-fields.tmp";
    FILE* stream = fopen(name, "wb+");
    char block[256], marker;
    long count;
    int i, passed = 0;

    if (!stream) return 0;
    memset(block, 'A', sizeof(block));
    for (i = 0; i < 256; i++)
        if (fwrite(block, 1, sizeof(block), stream) != sizeof(block)) goto finish;
    if (fputs(" Z", stream) == EOF || fseek(stream, 0L, SEEK_SET) != 0) goto finish;
    if (FSCAN(stream, "%*s%ln%c", &count, &marker) != 1 ||
        count != 65536L || marker != ' ' || getc(stream) != 'Z') goto finish;
    if (fseek(stream, 0L, SEEK_SET) != 0) goto finish;
    if (FSCAN(stream, "%*[A]%ln%c", &count, &marker) != 1 ||
        count != 65536L || marker != ' ' || getc(stream) != 'Z') goto finish;
    if (fseek(stream, 0L, SEEK_SET) != 0) goto finish;
    if (FSCAN(stream, "%*65535[A]%ln%c", &count, &marker) != 1 ||
        count != 65535L || marker != 'A' || getc(stream) != ' ') goto finish;
    if (fseek(stream, 0L, SEEK_SET) != 0) goto finish;
    if (FSCAN(stream, "%*65535s%ln%c", &count, &marker) != 1 ||
        count != 65535L || marker != 'A' || getc(stream) != ' ') goto finish;
    passed = 1;
finish:
    if (fclose(stream) != 0) passed = 0;
    if (remove(name) != 0) passed = 0;
    return passed;
}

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
    if (!byte_fields()) return 19;
    if (!wide_character_fields()) return 20;
    puts("ACK integer scanf regressions ok");
    return 0;
}
