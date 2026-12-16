/* Bounds in the integer-only formatter used on small targets. */
#include <limits.h>
#include <stdio.h>
#include <string.h>

#ifdef NATIVE_PRINTF
extern int ack_test_sprintf(char*, const char*, ...);
#define PRINT(buffer, size, ...) ack_test_sprintf(buffer, __VA_ARGS__)
#else
#define PRINT snprintf
#endif

int main(void)
{
    static const char digits[3] = {'a', 'b', 'c'};
    char output[16];
    int written = -1;
    const char* too_wide = "%999999999999999999d";
    const char* too_precise = "%.999999999999999999d";

    if (PRINT(output, sizeof output, "%*d%n", INT_MIN, 7, &written) != -1 ||
        written != -1 || output[0] != '\0') return 1;
    if (PRINT(output, sizeof output, too_wide, 7) != -1 || output[0] != '\0') return 2;
    if (PRINT(output, sizeof output, too_precise, 7) != -1 || output[0] != '\0') return 3;
    if (PRINT(output, sizeof output, "A%*s%n", INT_MAX, "", &written) != -1 ||
        written != -1 || strcmp(output, "A") != 0) return 4;
    if (PRINT(output, sizeof output, "B%.*d", INT_MAX, 7) != -1 ||
        strcmp(output, "B") != 0) return 5;
    if (PRINT(output, sizeof output, "%.3s%n", digits, &written) != 3 ||
        written != 3 || strcmp(output, "abc") != 0) return 6;
    if (PRINT(output, sizeof output, "%*.*d", -6, INT_MIN, 7) != 6 ||
        strcmp(output, "7     ") != 0) return 7;
#if _EM_WSIZE == 2 && !defined(NATIVE_PRINTF)
    if (PRINT(output, sizeof output, "%*s", INT_MAX, "") != INT_MAX ||
        strcmp(output, "               ") != 0) return 8;
    if (PRINT(output, sizeof output, "%*sX", INT_MAX, "") != -1 ||
        strcmp(output, "               ") != 0) return 9;
#endif
    puts("ACK lean printf bounds passed");
    return 0;
}
