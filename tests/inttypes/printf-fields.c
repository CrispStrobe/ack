/* Integer output fields: independent expected bytes, counts and argument order.
 * Floating output and new length modifiers are deliberately separate work.
 */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef NATIVE_PRINTF
extern int ack_test_sprintf(char*, const char*, ...);
extern int ack_test_failing_printf(char*, int, int*, const char*, ...);
#define PRINT ack_test_sprintf
#else
#define PRINT sprintf
#endif

static int failures, checks;
static char actual_storage[2050], expected[2048];
#define actual (actual_storage + 1)

static void check(int condition, const char* format, const char* property)
{
    checks++;
    if (!condition)
    {
        printf("FAIL printf-fields %s: %s\n", format, property);
        failures++;
    }
}

/* The oracle is a byte sequence with explicitly supplied section lengths.
 * It does not parse a printf format or derive padding from its flags.
 */
static void expect_field(int before, const char* prefix, int zeroes,
    const char* digits, int after)
{
    char* p = expected;
    while (before--) *p++ = ' ';
    while (*prefix) *p++ = *prefix++;
    while (zeroes--) *p++ = '0';
    while (*digits) *p++ = *digits++;
    while (after--) *p++ = ' ';
    *p++ = '|'; *p++ = '2'; *p++ = '3'; *p = '\0';
    memset(actual_storage, 'Z', sizeof(actual_storage));
}

static void result(const char* format, int returned, int count)
{
    int length = strlen(expected);
    check(returned == length, format, "return count");
    check(count == length, format, "%n count / following argument");
    check(strlen(actual) == length, format, "output length");
    check(strcmp(actual, expected) == 0 && actual_storage[0] == 'Z'
        && actual[length + 1] == 'Z'
        && actual_storage[sizeof(actual_storage) - 1] == 'Z',
        format, "exact output / destination guards");
}

#define FIELD(format, width, precision, value, before, prefix, zeroes, digits, after) \
    do { \
        int r, n = -1; \
        expect_field(before, prefix, zeroes, digits, after); \
        r = PRINT(actual, format "|%u%n", width, precision, value, 23U, &n); \
        result(format, r, n); \
    } while (0)

static void fields(void)
{
    int r, n;

    /* The old cutoff is crossed in both literal and dynamic precision. */
    expect_field(0, "", 128, "7", 0);
    n = -1; r = PRINT(actual, "%.129d|%u%n", 7, 23U, &n);
    result("%.129d", r, n);
    FIELD("%*.*d", 0, 0, 0, 0, "", 0, "", 0);
    FIELD("%*.*d", 0, 1, 7, 0, "", 0, "7", 0);
    FIELD("%*.*d", 0, 127, 7, 0, "", 126, "7", 0);
    FIELD("%*.*d", 0, 128, 7, 0, "", 127, "7", 0);
    FIELD("%*.*d", 0, 129, 7, 0, "", 128, "7", 0);
    FIELD("%*.*d", 0, 256, 7, 0, "", 255, "7", 0);
    FIELD("%*.*d", 0, 512, 7, 0, "", 511, "7", 0);
    FIELD("%*.*d", 0, 129, 0, 0, "", 129, "", 0);
    FIELD("%*.*d", 0, 129, -7, 0, "-", 128, "7", 0);
    FIELD("%+*.*d", 0, 129, 7, 0, "+", 128, "7", 0);
    FIELD("% *.*d", 0, 129, 7, 0, " ", 128, "7", 0);
    FIELD("%+ *.*d", 0, 129, 7, 0, "+", 128, "7", 0);
    FIELD("%*.*d", 134, 129, 7, 5, "", 128, "7", 0);
    FIELD("%*.*d", 134, 129, -7, 4, "-", 128, "7", 0);
    FIELD("%0*.*d", 134, 129, -7, 4, "-", 128, "7", 0);
    FIELD("%-*.*d", 134, 129, -7, 0, "-", 128, "7", 4);
    FIELD("%0-*.*d", 134, 129, -7, 0, "-", 128, "7", 4);
    FIELD("%*.*d", -134, 129, -7, 0, "-", 128, "7", 4);
    FIELD("%*.*d", 3, 129, -7, 0, "-", 128, "7", 0);
    FIELD("%0*.*d", 6, -1, -7, 0, "-", 4, "7", 0);
    FIELD("%*.*d", 6, -1, -7, 4, "-", 0, "7", 0);
    FIELD("%+*.*d", 4, 0, 0, 3, "+", 0, "", 0);
    FIELD("% *.*d", 4, 0, 0, 3, " ", 0, "", 0);
    FIELD("%*.*i", 0, 129, -17, 0, "-", 127, "17", 0);

    /* All supported integer conversions, including the existing binary
     * extension, use the same precision rule. */
    FIELD("%*.*u", 0, 129, 42U, 0, "", 127, "42", 0);
    FIELD("%*.*o", 0, 129, 9U, 0, "", 127, "11", 0);
    FIELD("%#*.*o", 0, 129, 9U, 0, "", 127, "11", 0);
    FIELD("%#*.*o", 0, 1, 9U, 0, "0", 0, "11", 0);
    FIELD("%#*.*o", 0, 3, 9U, 0, "0", 0, "11", 0);
    FIELD("%#*.*o", 0, 0, 0U, 0, "", 1, "", 0);
    FIELD("%#*.*o", 0, 129, 0U, 0, "", 129, "", 0);
    FIELD("%#*.*o", 134, 129, 9U, 5, "", 127, "11", 0);
    FIELD("%#-*.*o", 134, 129, 9U, 0, "", 127, "11", 5);
    FIELD("%*.*x", 0, 129, 0xabcU, 0, "", 126, "abc", 0);
    FIELD("%#*.*x", 0, 129, 0xabcU, 0, "0x", 126, "abc", 0);
    FIELD("%#*.*X", 0, 129, 0xabcU, 0, "0X", 126, "ABC", 0);
    FIELD("%#0*.*x", 136, 129, 0xabcU, 5, "0x", 126, "abc", 0);
    FIELD("%#-*.*x", 136, 129, 0xabcU, 0, "0x", 126, "abc", 5);
    FIELD("%#*.*x", 0, 0, 0U, 0, "", 0, "", 0);
    FIELD("%#*.*x", 0, 129, 0U, 0, "", 129, "", 0);
    FIELD("%#0*.*x", 8, -1, 0xabcU, 0, "0x", 3, "abc", 0);
    FIELD("%#0*.*x", 8, -1, 0U, 0, "", 8, "", 0);
    FIELD("%*.*b", 0, 129, 5U, 0, "", 126, "101", 0);

    /* h, l and ll preserve promotions and consume exactly one argument. */
    FIELD("%*.*hd", 0, 129, (short)-32767, 0, "-", 124, "32767", 0);
    FIELD("%*.*hu", 0, 129, (unsigned short)65535U, 0, "", 124, "65535", 0);
    FIELD("%*.*ld", 0, 129, -2147483647L, 0, "-", 119, "2147483647", 0);
    FIELD("%*.*lu", 0, 129, 4294967295UL, 0, "", 119, "4294967295", 0);
    FIELD("%#*.*lx", 0, 129, 0xabcdefUL, 0, "0x", 123, "abcdef", 0);
    FIELD("%#*.*lo", 0, 129, 9UL, 0, "", 127, "11", 0);
    FIELD("%*.*lb", 0, 129, 5UL, 0, "", 126, "101", 0);
#if _EM_LLSIZE == 8
    FIELD("%*.*lld", 0, 256, -1234567890123LL, 0, "-", 243, "1234567890123", 0);
    FIELD("%+*.*lld", 262, 256, 1234567890123LL, 5, "+", 243, "1234567890123", 0);
    FIELD("%*.*llu", 0, 256, 18446744073709551615ULL, 0, "", 236, "18446744073709551615", 0);
    FIELD("%#*.*llx", 0, 256, 0xabcdef0123456789ULL, 0, "0x", 240, "abcdef0123456789", 0);
    FIELD("%#*.*llX", 0, 256, 0xabcdef0123456789ULL, 0, "0X", 240, "ABCDEF0123456789", 0);
    FIELD("%#*.*llo", 0, 256, 9ULL, 0, "", 254, "11", 0);
    FIELD("%*.*llb", 0, 256, 5ULL, 0, "", 253, "101", 0);
    FIELD("%#*.*llx", 0, 0, 0ULL, 0, "", 0, "", 0);
    FIELD("%#*.*llo", 0, 0, 0ULL, 0, "", 1, "", 0);
    FIELD("%+*.*lld", 4, 0, 0LL, 3, "+", 0, "", 0);
#endif

    /* ACK's documented-by-implementation pointer spelling remains stable.
     * Precision applies to the digits, not the 0x prefix. */
    FIELD("%*.*p", 0, 129, (void*)0x123, 0, "0x", 126, "123", 0);
    FIELD("%0*.*p", 136, 129, (void*)0x123, 0, "0x", 131, "123", 0);
    FIELD("%-*.*p", 136, 129, (void*)0x123, 0, "0x", 126, "123", 5);
    FIELD("%*.*p", 0, 0, (void*)0, 0, "", 0, "", 0);

    /* All supported %n destinations observe streamed padding too. */
    {
        short sn = -1;
        long ln = -1;
        n = -1;
        r = PRINT(actual, "%.129d%hn:%ln%u%n", 7, &sn, &ln, 23U, &n);
        check(r == 132 && n == 132, "%n lengths", "return and int");
        check(sn == 129 && ln == 130, "%n lengths", "short and long");
    }
#if _EM_LLSIZE == 8
    {
        long long lln = -1;
        r = PRINT(actual, "%.256llu%lln", 42ULL, &lln);
        check(r == 256 && lln == 256, "%lln", "streamed precision count");
    }
#endif
}

static void minimums(void)
{
    const char* int_digits = sizeof(int) == 2 ? "32768" : "2147483648";
    const char* long_digits = sizeof(long) == 8 ? "9223372036854775808" : "2147483648";
    FIELD("%*.*d", 0, 0, INT_MIN, 0, "-", 0, int_digits, 0);
    FIELD("%*.*d", 0, 129, INT_MIN, 0, "-", 129 - strlen(int_digits), int_digits, 0);
    FIELD("%*.*ld", 0, 0, LONG_MIN, 0, "-", 0, long_digits, 0);
    FIELD("%*.*ld", 0, 129, LONG_MIN, 0, "-", 129 - strlen(long_digits), long_digits, 0);
    FIELD("%*.*hd", 0, 129, (short)SHRT_MIN, 0, "-", 124, "32768", 0);
#if _EM_LLSIZE == 8
    FIELD("%*.*lld", 0, 0, LLONG_MIN, 0, "-", 0, "9223372036854775808", 0);
    FIELD("%*.*lld", 0, 256, LLONG_MIN, 0, "-", 237, "9223372036854775808", 0);
#endif
}

#ifdef NATIVE_PRINTF
static void output_failures(void)
{
    static const int stops[] = {0, 1, 4, 5, 6, 127, 128, 129, 130, 132, 136, 137};
    unsigned k;
    int r, calls, n;
    /* Independent complete output, then fail at spaces, prefix, precision
     * zeroes, value digits and the following separator/argument. */
    expect_field(5, "0x", 126, "abc", 0);
    for (k = 0; k < sizeof(stops) / sizeof(stops[0]); k++)
    {
        n = -1;
        r = ack_test_failing_printf(actual, stops[k], &calls,
            "%#136.129x|%u%n", 0xabcU, 23U, &n);
        check(r == -1, "callback error", "negative return");
        check(calls == stops[k] + 1, "callback error", "no calls after failure");
        check(n == -1, "callback error", "%n not reached");
        check(strlen(actual) == stops[k] && !memcmp(actual, expected, stops[k]),
            "callback error", "exact accepted output");
    }
}
#endif

int main(int argc, char** argv)
{
    int only_minimums = argc > 1 && !strcmp(argv[1], "minimum");
    int only_fields = argc > 1 && !strcmp(argv[1], "fields");
    if (!only_minimums)
    {
        fields();
#ifdef NATIVE_PRINTF
        output_failures();
#endif
    }
    if (!only_fields)
        minimums();
    if (failures)
    {
        printf("ACK integer printf fields: %d of %d checks failed\n", failures, checks);
        return 1;
    }
    printf("ACK integer printf fields: %d checks passed\n", checks);
    return 0;
}
