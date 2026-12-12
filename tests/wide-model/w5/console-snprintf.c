#include <stdarg.h>
#include <stdio.h>
#include <string.h>

static int format(char *buffer, size_t size, const char *pattern, ...)
{
    va_list args;
    int count;
    va_start(args, pattern);
    count = vsnprintf(buffer, size, pattern, args);
    va_end(args);
    return count;
}

int main(void)
{
    char buffer[12];
    buffer[0] = 'X';
    buffer[1] = 'Y';
    buffer[5] = 'Z';
    if (snprintf(NULL, 0, "%d:%zu", -3, (size_t)4294967297UL) != 13)
        return 20;
    if (snprintf(buffer, 0, "%s", "abc") != 3 || buffer[0] != 'X')
        return 21;
    if (snprintf(buffer, 1, "%s", "abc") != 3 || buffer[0] || buffer[1] != 'Y')
        return 22;
    if (format(buffer, 5, "%s:%d", "abc", 27) != 6 ||
        memcmp(buffer, "abc:", 5) || buffer[5] != 'Z')
        return 23;
    if (format(buffer, sizeof(buffer), "%c%c%c", 'A', 0, 'B') != 3 ||
        buffer[0] != 'A' || buffer[1] || buffer[2] != 'B' || buffer[3])
        return 24;
    return 0;
}
