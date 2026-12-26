/* Exercise the actual target ABI. check-stdio64.py supplies decimal input
 * and independently checks the decimal and hexadecimal output. */
#include <stdio.h>
#include <string.h>

#ifdef NATIVE_PRINTF
extern int ack_test_sprintf(char*, const char*, ...);
#define PRINT ack_test_sprintf
#else
#define PRINT sprintf
#endif

int main(void)
{
    char output[96];
    long long count = -1;

#if !ACKCONF_WANT_STDIO_LONG_LONG
    /* ACK treats the second l as an unknown conversion. Neither ll
     * conversion may consume arguments or write through the pointer. */
    if (PRINT(output, "x%lln", &count) != 3 || strcmp(output, "xln") || count != -1)
        return 11;
    if (PRINT(output, "%llu", 18446744073709551615ULL) != 2 || strcmp(output, "lu"))
        return 12;
#endif

#ifndef NATIVE_PRINTF
    {
        double f = -1;
        long n = -1;
        if (sscanf("42", "%ld", &n) != 1 || n != 42 ||
            sprintf(output, "%ld", n) != 2 || strcmp(output, "42"))
            return 13;
#if ACKCONF_WANT_STDIO_FLOAT
        if (sscanf("1.5", "%lf", &f) != 1 || f != 1.5 ||
            sprintf(output, "%.1f", f) != 3 || strcmp(output, "1.5"))
            return 14;
#else
        if (sscanf("1.5", "%lf", &f) != 0 || f != -1 ||
            sprintf(output, "%.1f", 1.5) != 1 || strcmp(output, "f"))
            return 15;
#endif
    }
#if ACKCONF_WANT_STDIO_LONG_LONG
    {
        char line[64], marker;
        long long s = 17;
        unsigned long long u = 23;
        if (sscanf("+!", "%lld%lln", &s, &count) != 0 || s != 17 || count != -1)
            return 16;
        if (sscanf("0xZ", "%llx%lln", &u, &count) != 0 || u != 23 || count != -1)
            return 17;
        while (fgets(line, sizeof line, stdin))
        {
            int length;
            marker = 0;
            count = -1;
            if (line[0] == 'I')
            {
                if (sscanf(line + 1, "%lld%lln%c", &s, &count, &marker) != 2)
                    return 18;
                u = (unsigned long long)s;
                length = sprintf(output, "%lld", s);
            }
            else if (line[0] == 'U')
            {
                if (sscanf(line + 1, "%llu%lln%c", &u, &count, &marker) != 2)
                    return 19;
                length = sprintf(output, "%llu", u);
            }
            else
                return 20;
            if (marker != '!' || count != length || length != strlen(output))
                return 21;
            count = -1;
            if (printf("%c%s %016llx%lln\n", line[0], output, u, &count) != length + 19 ||
                count != length + 18)
                return 22;
        }
        if (ferror(stdin))
            return 23;
    }
#else
    if (sscanf("42", "%lld", &count) != 0 || count != -1)
        return 24;
#endif
    puts("stdio64 ok");
#endif
    return 0;
}
