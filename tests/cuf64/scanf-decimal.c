/* Decimal scanf fields must preserve the value, width and next input byte. */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#ifdef NATIVE_SCANF
extern int ack_test_scan(const char*, const char*, ...);
extern int ack_test_fscan(FILE*, const char*, ...);
#define sscanf ack_test_scan
#define fscanf ack_test_fscan
#endif

static int stream_fields(FILE* stream)
{
    char block[256];
    char marker;
    long count;
    double value;
    int i;

    memset(block, '0', sizeof(block));
    for (i = 0; i < 256; i++)
        if (fwrite(block, 1, sizeof(block), stream) != sizeof(block)) return 0;
    if (fputs("2.5e+1!", stream) == EOF || fseek(stream, 0L, SEEK_SET) != 0) return 0;
    if (fscanf(stream, "%lf%ln%c", &value, &count, &marker) != 2 ||
        value != 25.0 || count != 65542L || marker != '!') return 0;
    if (fseek(stream, 0L, SEEK_SET) != 0) return 0;
    if (fscanf(stream, "%*65537f%ln", &count) != 0 ||
        count != 65537L || getc(stream) != '.') return 0;
    if (fseek(stream, 0L, SEEK_SET) != 0) return 0;
    if (fscanf(stream, "%*f%ln", &count) != 0 ||
        count != 65542L || getc(stream) != '!') return 0;
    if (fseek(stream, 65536L, SEEK_SET) != 0) return 0;
    value = -1.0;
    if (fscanf(stream, "%5lf", &value) != 0 || value != -1.0 || getc(stream) != '1') return 0;
    return 1;
}

int main(void)
{
    static char fraction[1010];
    const char* name = "ack-scanf-decimal.tmp";
    char marker;
    int count, stream_ok;
    double value;
    long double extended;
    float small;
    FILE* stream;

    if (sscanf(" \t-.125E+2!", "%lf%n%c", &value, &count, &marker) != 2 ||
        value != -12.5 || count != 10 || marker != '!') return 1;
    if (sscanf("1.5e2", "%3f%c", &small, &marker) != 2 ||
        small != 1.5 || marker != 'e') return 2;
    if (sscanf("+3.5", "%Lg%n", &extended, &count) != 1 ||
        extended != 3.5 || count != 4) return 3;
    if (sscanf("", "%lf", &value) != EOF) return 4;
    value = -1.0;
    if (sscanf("+.!", "%lf", &value) != 0 || value != -1.0) return 5;
    if (sscanf("1e+!", "%lf", &value) != 0 || value != -1.0) return 6;
    if (sscanf("091", "%0lf", &value) != 0 || value != -1.0) return 7;

    fraction[0] = '0';
    fraction[1] = '.';
    memset(fraction + 2, '0', 1000);
    strcpy(fraction + 1002, "1e1001!");
    if (sscanf(fraction, "%lf%n%c", &value, &count, &marker) != 2 ||
        value != 1.0 || count != 1008 || marker != '!') return 8;
    errno = 0;
    if (sscanf("1e999999999999999999999!", "%*f%c", &marker) != 1 ||
        marker != '!' || errno != 0) return 9;

    stream = fopen(name, "wb+");
    if (!stream) return 10;
    stream_ok = stream_fields(stream);
    if (fclose(stream) != 0) stream_ok = 0;
    if (remove(name) != 0) stream_ok = 0;
    return stream_ok ? 0 : 11;
}
