#include <stdio.h>
#include <stdlib.h>

static void first(void) { fputc('A', stdout); }
static void last(void) { fputc('C', stdout); }
static void second(void)
{
    fputc('B', stdout);
    if (atexit(last))
        fputc('!', stdout);
}

int main(int argc, char **argv)
{
    if (atexit(first) || atexit(second))
        return 80;
#ifndef ACK_TEST_RETURN_ONLY
    if (argc == 2)
        exit(37);
#endif
    return 23;
}
