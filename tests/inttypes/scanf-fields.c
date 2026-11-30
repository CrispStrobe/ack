/* Integer fields have no implicit scanf length limit.  Every assigned value
 * below is representable; large overflowing digit strings are suppressed.
 * Expectations are explicit, not comparisons with a host scanf extension.
 */
#include <errno.h>
#include <limits.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#ifdef NATIVE_SCANF
extern int ack_test_scan(const char *, const char *, ...);
extern int ack_test_vfscan(FILE *, const char *, va_list);
extern int ack_test_fscan(FILE *, const char *, ...);
#define STRING_SCAN ack_test_scan
#define VFSCAN ack_test_vfscan
#define FSCAN ack_test_fscan
#else
#define STRING_SCAN sscanf
#define VFSCAN vfscanf
#define FSCAN fscanf
#endif

/* The harness runs this fixture in its private working directory. */
#define STREAM_FILE "ack-scanf-fields.tmp"

static char input[4200];
static int (*scan)(const char *, const char *, ...);
static int file_mode, next_char, next_next_char;
static int checks, failures, case_number;

#define CHECK(condition) do { \
    checks++; \
    if (!(condition)) { \
        if (failures < 16) \
            printf("FAIL integer scanf fields: %s case %d line %d\n", \
                file_mode ? "file" : "string", case_number, __LINE__); \
        failures++; \
    } \
} while (0)

/* A fresh real FILE keeps EOF and unread-byte checks independent of the
 * scanner's character counters.  No writes follow the transition to input.
 */
static int file_scan(const char *text, const char *format, ...)
{
    FILE *stream;
    va_list args;
    int result, close_result, remove_result;
    stream = fopen(STREAM_FILE, "wb+");
    if (!stream)
        return -2;
    if (fputs(text, stream) == EOF || fseek(stream, 0L, SEEK_SET))
    {
        fclose(stream);
        remove(STREAM_FILE);
        return -2;
    }
    va_start(args, format);
    result = VFSCAN(stream, format, args);
    va_end(args);
    next_char = getc(stream);
    next_next_char = getc(stream);
    close_result = fclose(stream);
    remove_result = remove(STREAM_FILE);
    if (close_result || remove_result)
        return -2;
    return result;
}

static void tail(int first, int second)
{
    if (file_mode)
    {
        CHECK(next_char == first);
        CHECK(next_next_char == second);
    }
}

static int field(const char *prefix, int zeros, const char *suffix)
{
    int start;
    strcpy(input, prefix);
    start = strlen(prefix);
    memset(input + start, '0', zeros);
    strcpy(input + start + zeros, suffix);
    return strlen(input) - 2; /* suffix ends in the two unread markers */
}

static void base_fields(void)
{
    static int lengths[] = { 1, 127, 511, 512, 513, 1024, 4096 };
    static struct
    {
        const char *prefix, *suffix, *conversion;
        int expected, signed_value;
    } cases[] = {
        { "", "7ZQ", "d", 7, 1 },
        { "+", "7ZQ", "d", 7, 1 },
        { "-", "7ZQ", "d", -7, 1 },
        { "", "7ZQ", "i", 7, 1 },
        { "-0x", "1aZQ", "i", -26, 1 },
        { "", "7ZQ", "u", 7, 0 },
        { "+", "7ZQ", "u", 7, 0 },
        { "-", "0ZQ", "u", 0, 0 },
        { "", "17ZQ", "o", 15, 0 },
        { "0x", "aBZQ", "x", 171, 0 },
        { "0X", "AbZQ", "X", 171, 0 },
        { "", "fZQ", "x", 15, 0 },
        { "", "101ZQ", "b", 5, 0 }
    };
    int i, j, value, count, result, length;
    unsigned uvalue;
    char marker, format[32];
    for (i = 0; i < (int)(sizeof(lengths) / sizeof(lengths[0])); i++)
    {
        for (j = 0; j < (int)(sizeof(cases) / sizeof(cases[0])); j++)
        {
            case_number++;
            length = field(cases[j].prefix, lengths[i] - 1, cases[j].suffix);
            sprintf(format, "%%%s%%n%%c", cases[j].conversion);
            value = -99; uvalue = 99; count = -1; marker = '?';
            if (cases[j].signed_value)
                result = scan(input, format, &value, &count, &marker);
            else
                result = scan(input, format, &uvalue, &count, &marker);
            CHECK(result == 2);
            CHECK(cases[j].signed_value ? value == cases[j].expected :
                uvalue == (unsigned)cases[j].expected);
            CHECK(count == length);
            CHECK(marker == 'Z');
            tail('Q', EOF);
        }
    }
}

static void destination_fields(void)
{
    struct { unsigned char before; signed char value; unsigned char after; } byte;
    struct { unsigned char before; unsigned char value; unsigned char after; } ubyte;
    short half, short_count;
    unsigned short uhalf;
    signed char char_count;
    int value, count, length;
    unsigned uvalue;
    long lvalue, long_count;
    unsigned long ulvalue;
    char marker, digits[100];
    void *pointer;
#if _EM_LLSIZE == 8
    long long llvalue, llcount;
    unsigned long long ullvalue;
#endif

    half = 0; short_count = -1; uhalf = 0; char_count = -1;
    value = 0; count = -1; uvalue = 0; lvalue = 0; long_count = -1;
    ulvalue = 0; marker = '?';
#if _EM_LLSIZE == 8
    llvalue = 0; llcount = -1; ullvalue = 0;
#endif

    case_number++;
    byte.before = 0xa5; byte.after = 0x5a; byte.value = 0;
    length = field("-", 1024, "128ZQ");
    CHECK(scan(input, "%hhd%hn%c", &byte.value, &short_count, &marker) == 2);
    CHECK(byte.value == -128 && byte.before == 0xa5 && byte.after == 0x5a);
    CHECK(short_count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    ubyte.before = 0xa5; ubyte.after = 0x5a; ubyte.value = 0;
    length = field("", 1024, "255ZQ");
    CHECK(scan(input, "%hhu%n%c", &ubyte.value, &count, &marker) == 2);
    CHECK(ubyte.value == 255 && ubyte.before == 0xa5 && ubyte.after == 0x5a);
    CHECK(count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("-", 1024, "32768ZQ");
    CHECK(scan(input, "%hd%ln%c", &half, &long_count, &marker) == 2);
    CHECK(half == (-32767 - 1) && long_count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("", 1024, "65535ZQ");
    CHECK(scan(input, "%hu%n%c", &uhalf, &count, &marker) == 2);
    CHECK(uhalf == 65535U && count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    sprintf(digits, "%dZQ", INT_MAX);
    length = field("", 1024, digits);
    CHECK(scan(input, "%d%n%c", &value, &count, &marker) == 2);
    CHECK(value == INT_MAX && count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    sprintf(digits, "%dZQ", INT_MIN);
    length = field("-", 1024, digits + 1);
    CHECK(scan(input, "%d%n%c", &value, &count, &marker) == 2);
    CHECK(value == INT_MIN && count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    sprintf(digits, "%uZQ", UINT_MAX);
    length = field("", 1024, digits);
    CHECK(scan(input, "%u%n%c", &uvalue, &count, &marker) == 2);
    CHECK(uvalue == UINT_MAX && count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    sprintf(digits, "%ldZQ", LONG_MAX);
    length = field("+", 1024, digits);
    CHECK(scan(input, "%ld%ln%c", &lvalue, &long_count, &marker) == 2);
    CHECK(lvalue == LONG_MAX && long_count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    sprintf(digits, "%ldZQ", LONG_MIN);
    length = field("-", 1024, digits + 1);
    CHECK(scan(input, "%ld%ln%c", &lvalue, &long_count, &marker) == 2);
    CHECK(lvalue == LONG_MIN && long_count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    sprintf(digits, "%luZQ", ULONG_MAX);
    length = field("", 1024, digits);
    CHECK(scan(input, "%lu%ln%c", &ulvalue, &long_count, &marker) == 2);
    CHECK(ulvalue == ULONG_MAX && long_count == length && marker == 'Z');
    tail('Q', EOF);

#if _EM_LLSIZE == 8
    case_number++;
    length = field("", 1024, "9223372036854775807ZQ");
    CHECK(scan(input, "%lld%lln%c", &llvalue, &llcount, &marker) == 2);
    CHECK(llvalue == 9223372036854775807LL && llcount == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("-", 1024, "9223372036854775808ZQ");
    CHECK(scan(input, "%lld%lln%c", &llvalue, &llcount, &marker) == 2);
    CHECK(llvalue == (-9223372036854775807LL - 1) && llcount == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("", 1024, "18446744073709551615ZQ");
    CHECK(scan(input, "%llu%lln%c", &ullvalue, &llcount, &marker) == 2);
    CHECK(ullvalue == 18446744073709551615ULL && llcount == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("0x", 1024, "ffffffffffffffffZQ");
    CHECK(scan(input, "%llx%lln%c", &ullvalue, &llcount, &marker) == 2);
    CHECK(ullvalue == 18446744073709551615ULL && llcount == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("", 1024, "1777777777777777777777ZQ");
    CHECK(scan(input, "%llo%lln%c", &ullvalue, &llcount, &marker) == 2);
    CHECK(ullvalue == 18446744073709551615ULL && llcount == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("", 1024,
        "1111111111111111111111111111111111111111111111111111111111111111ZQ");
    CHECK(scan(input, "%llb%lln%c", &ullvalue, &llcount, &marker) == 2);
    CHECK(ullvalue == 18446744073709551615ULL && llcount == length && marker == 'Z');
    tail('Q', EOF);
#endif

    /* %hhn is checked only when its result fits signed char. */
    case_number++;
    length = field("", 99, "7ZQ");
    CHECK(scan(input, "%d%hhn%c", &value, &char_count, &marker) == 2);
    CHECK(value == 7 && char_count == length && marker == 'Z');
    tail('Q', EOF);

    /* Add zero padding to the implementation's own %p spelling. */
    case_number++;
    sprintf(digits, "%p", (void *)input);
    if (digits[0] == '0' && (digits[1] == 'x' || digits[1] == 'X'))
        field("0x", 1024, digits + 2);
    else
        field("", 1024, digits);
    strcat(input, "ZQ");
    length = strlen(input) - 2;
    pointer = (void *)0; count = -1;
    CHECK(scan(input, "%p%n%c", &pointer, &count, &marker) == 2);
    CHECK(pointer == (void *)input && count == length && marker == 'Z');
    tail('Q', EOF);
}

static void widths_and_suppression(void)
{
    static int widths[] = { 1, 127, 511, 512, 513, 1024, 4096, 4097, 4098, 4100 };
    int i, value, count, expected, length;
    char marker, format[64];

    field("", 4096, "17ZQ");
    for (i = 0; i < (int)(sizeof(widths) / sizeof(widths[0])); i++)
    {
        case_number++;
        sprintf(format, "%%%dd%%n%%c", widths[i]);
        value = -99; count = -1; marker = '?';
        CHECK(scan(input, format, &value, &count, &marker) == 2);
        expected = widths[i] < 4097 ? 0 : widths[i] == 4097 ? 1 : 17;
        CHECK(value == expected);
        CHECK(count == (widths[i] < 4098 ? widths[i] : 4098));
        CHECK(marker == (widths[i] < 4096 ? '0' : widths[i] == 4096 ? '1' :
            widths[i] == 4097 ? '7' : 'Z'));
        if (widths[i] < 4095)
            tail('0', '0');
        else if (widths[i] == 4096)
            tail('7', 'Z');
        else if (widths[i] == 4097)
            tail('Z', 'Q');
        else
            tail('Q', EOF);
    }

    case_number++;
    length = field(" \t-", 1024, "17ZQ");
    CHECK(scan(input, "%1027d%n%c", &value, &count, &marker) == 2);
    CHECK(value == -17 && count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    length = field("-0x", 1024, "17ZQ");
    CHECK(scan(input, "%1029i%n%c", &value, &count, &marker) == 2);
    CHECK(value == -23 && count == length && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    field("", 1024, "17ZQ");
    CHECK(scan(input, "%*1025d%n%c", &count, &marker) == 1);
    CHECK(count == 1025 && marker == '7');
    tail('Z', 'Q');

    /* No conversion to a destination type occurs for suppressed fields. */
    case_number++;
    memset(input, '9', 4096);
    strcpy(input + 4096, " 17ZQ");
    errno = 0;
    CHECK(scan(input, "%*d%n %d%c", &count, &value, &marker) == 2);
    CHECK(count == 4096 && value == 17 && marker == 'Z');
    CHECK(errno == 0);
    tail('Q', EOF);

    case_number++;
    memset(input, '9', 4096);
    strcpy(input + 4096, "ZQ");
    CHECK(scan(input, "%*4100u%n%c", &count, &marker) == 1);
    CHECK(count == 4096 && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    field("-0x", 1024, "fZQ");
    CHECK(scan(input, "%*i%n%c", &count, &marker) == 1);
    CHECK(count == 1028 && marker == 'Z');
    tail('Q', EOF);

    case_number++;
    field("", 1024, "7ZQ");
    CHECK(scan(input, "%999999999999999999999999999999999999999999999999999999d%n%c",
        &value, &count, &marker) == 2);
    CHECK(value == 7 && count == 1025 && marker == 'Z');
    tail('Q', EOF);
}

static void matching_and_end(void)
{
    int i, length, value, count;
    static int bytes[] = { 0x80, 0xff };
    unsigned uvalue;
    char marker;

    case_number++;
    value = 99; count = -1;
    CHECK(scan("", "%d%n", &value, &count) == EOF);
    CHECK(value == 99 && count == -1);
    tail(EOF, EOF);

    case_number++;
    CHECK(scan(" \t", "%d%n", &value, &count) == EOF);
    CHECK(value == 99 && count == -1);
    tail(EOF, EOF);

    case_number++;
    CHECK(scan("ZQ", "%d%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail('Z', 'Q');

    case_number++;
    CHECK(scan("-ZQ", "%d%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail('Z', 'Q');

    case_number++;
    CHECK(scan("+", "%d%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail(EOF, EOF);

    /* scanf consumes an incomplete input item, then reports matching
     * failure.  strtol's end-pointer rule for 0x is deliberately different.
     */
    case_number++;
    CHECK(scan("0xZQ", "%i%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail('Z', 'Q');

    case_number++;
    CHECK(scan("-0XZQ", "%i%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail('Z', 'Q');

    case_number++;
    uvalue = 99;
    CHECK(scan("0xZQ", "%x%n", &uvalue, &count) == 0);
    CHECK(uvalue == 99 && count == -1);
    tail('Z', 'Q');

    case_number++;
    CHECK(scan("0xZQ", "%1i%n%c", &value, &count, &marker) == 2);
    CHECK(value == 0 && count == 1 && marker == 'x');
    tail('Z', 'Q');

    case_number++;
    value = 99; count = -1;
    CHECK(scan("0xZQ", "%2i%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail('Z', 'Q');

    case_number++;
    CHECK(scan("0x", "%i%n", &value, &count) == 0);
    CHECK(value == 99 && count == -1);
    tail(EOF, EOF);

    case_number++;
    CHECK(scan("0xZQ", "%*i%n", &count) == 0);
    CHECK(count == -1);
    tail('Z', 'Q');

    case_number++;
    field("", 1024, "8ZQ");
    CHECK(scan(input, "%i%n%c", &value, &count, &marker) == 2);
    CHECK(value == 0 && count == 1024 && marker == '8');
    tail('Z', 'Q');

    case_number++;
    field("", 1024, "xZQ");
    CHECK(scan(input, "%x%n%c", &uvalue, &count, &marker) == 2);
    CHECK(uvalue == 0 && count == 1024 && marker == 'x');
    tail('Z', 'Q');

    case_number++;
    CHECK(scan("0b1ZQ", "%b%n%c", &uvalue, &count, &marker) == 2);
    CHECK(uvalue == 0 && count == 1 && marker == 'b');
    tail('1', 'Z');

    case_number++;
    field("", 1024, "17");
    CHECK(scan(input, "%d%n", &value, &count) == 1);
    CHECK(value == 17 && count == 1026);
    tail(EOF, EOF);

    case_number++;
    CHECK(scan(input, "%*d%n", &count) == 0);
    CHECK(count == 1026);
    tail(EOF, EOF);

    /* A completed suppressed conversion precedes the later input failure,
     * so the result is zero assignments, not an initial EOF result.
     */
    case_number++;
    marker = '?';
    CHECK(scan(input, "%*d%c", &marker) == 0);
    CHECK(marker == '?');
    tail(EOF, EOF);

    case_number++;
    count = -1; marker = '?';
    CHECK(scan(input, "%d%n%c", &value, &count, &marker) == 1);
    CHECK(value == 17 && count == 1026 && marker == '?');
    tail(EOF, EOF);

    for (i = 0; i < (int)(sizeof(bytes) / sizeof(bytes[0])); i++)
    {
        case_number++;
        field("", 1024, "17");
        length = strlen(input);
        input[length] = (char)bytes[i];
        input[length + 1] = 'Q';
        input[length + 2] = '\0';
        CHECK(scan(input, "%d%n%c", &value, &count, &marker) == 2);
        CHECK(value == 17 && count == length && (unsigned char)marker == bytes[i]);
        tail('Q', EOF);

        case_number++;
        input[0] = (char)bytes[i]; input[1] = 'Q'; input[2] = '\0';
        value = 99; count = -1;
        CHECK(scan(input, "%d%n", &value, &count) == 0);
        CHECK(value == 99 && count == -1);
        tail(bytes[i], 'Q');
    }
}

/* Stream generation avoids a >64K object on the 16-bit target models.
 * %ln remains representable there even when an int cannot hold the count.
 */
static void long_stream(void)
{
    FILE *stream;
    unsigned long i, value;
    long count;
    char marker;
    file_mode = 1;
    value = 0; count = -1; marker = '?';
    case_number++;
    stream = fopen(STREAM_FILE, "wb+");
    CHECK(stream != (FILE *)0);
    if (!stream)
        return;
    for (i = 0; i < 70000UL; i++)
        if (putc('0', stream) == EOF)
            break;
    CHECK(i == 70000UL && fputs("17ZQ", stream) != EOF);
    CHECK(fseek(stream, 0L, SEEK_SET) == 0);
    CHECK(FSCAN(stream, "%lu%ln%c", &value, &count, &marker) == 2);
    CHECK(value == 17 && count == 70002L && marker == 'Z');
    CHECK(getc(stream) == 'Q' && getc(stream) == EOF);

    case_number++;
    CHECK(fseek(stream, 0L, SEEK_SET) == 0);
    CHECK(FSCAN(stream, "%70001lu%ln%c", &value, &count, &marker) == 2);
    CHECK(value == 1 && count == 70001L && marker == '7');
    CHECK(getc(stream) == 'Z' && getc(stream) == 'Q' && getc(stream) == EOF);

    case_number++;
    CHECK(fseek(stream, 0L, SEEK_SET) == 0);
    CHECK(FSCAN(stream, "%70002lu%ln%c", &value, &count, &marker) == 2);
    CHECK(value == 17 && count == 70002L && marker == 'Z');
    CHECK(getc(stream) == 'Q' && getc(stream) == EOF);

    case_number++;
    CHECK(fseek(stream, 0L, SEEK_SET) == 0);
    CHECK(FSCAN(stream, "%*70002u%ln%c", &count, &marker) == 1);
    CHECK(count == 70002L && marker == 'Z');
    CHECK(getc(stream) == 'Q' && getc(stream) == EOF);
    CHECK(fclose(stream) == 0);
    CHECK(remove(STREAM_FILE) == 0);
}

int main(void)
{
    for (file_mode = 0; file_mode != 2; file_mode++)
    {
        scan = file_mode ? file_scan : STRING_SCAN;
        base_fields();
        destination_fields();
        widths_and_suppression();
        matching_and_end();
    }
    long_stream();
    if (failures)
    {
        printf("ACK integer scanf fields: %d failures in %d checks\n", failures, checks);
        return 1;
    }
    printf("ACK integer scanf fields: %d checks passed\n", checks);
    return 0;
}
