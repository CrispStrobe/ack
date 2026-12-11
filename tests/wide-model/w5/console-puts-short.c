/* Deliberately short-write the first chunk, then verify the retry packet. */
#include <stdio.h>
#include <stddef.h>

static int calls;
static int stop;

long w5_darwin_write(int fd, const void *buffer, size_t size)
{
    const char *s = buffer;
    if (fd != 1)
        return -1;
    calls++;
    if (calls == 1 && size == 3 && s[0] == 'a')
        return 1;
    if (calls == 2 && size == 2 && s[0] == 'b') {
        if (stop)
            return 0;
        return 2;
    }
    if (calls == 3 && size == 1 && s[0] == '\n')
        return 1;
    return -1;
}

int main(int argc, char **argv)
{
    int result;
    if (argc != 1)
        stop = 1;
    result = puts("abc");
    if (stop) {
        if (result == EOF && calls == 2)
            return 0;
        return 22;
    }
    if (result != EOF && calls == 3)
        return 0;
    return 23;
}
