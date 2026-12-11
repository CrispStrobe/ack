/* Unbuffered stdout for the experimental Darwin target. Replace this with
 * the shared stdio implementation once its FILE runtime is available. */
#include <stdio.h>
#include <string.h>

extern long w5_darwin_write(int, const void *, size_t);

int puts(const char *s)
{
    size_t remaining = strlen(s);
    long count;

    while (remaining != 0) {
        count = w5_darwin_write(1, s, remaining);
        if (count <= 0)
            return EOF;
        s += count;
        remaining -= (size_t)count;
    }
    if (w5_darwin_write(1, "\n", 1) != 1)
        return EOF;
    return 0;
}
