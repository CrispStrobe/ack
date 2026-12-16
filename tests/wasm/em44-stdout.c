/* Exercise live stdout, buffered input and a native read with the pipe open. */
#include <stdio.h>

int main(int argc, char **argv)
{
    static const unsigned char tail[] = {0, 0xe9, 0xff};
    int i;
    fputs("ready\n", stdout);
    fflush(stdout);
    if (argc == 1)
        return 0;
    if (argv[1][0] == 'r')
    {
        int byte = getchar();
        if (byte == EOF)
            return ferror(stdin) ? 5 : 4;
        return putchar(byte) == EOF ? 5 : 0;
    }
    if (argv[1][0] == 'b')
    {
        for (i = 0; i < 30; ++i)
            fputs("prelude\n", stdout);
        fputs("ready-after-burst\npartial", stdout);
        fflush(stdout);
        for (;;) {}
    }
    if (argv[1][0] == 's')
        for (;;) {}
    for (i = 0; i < 9000; ++i)
        putchar('\n');
    fwrite(tail, 1, sizeof(tail), stdout);
    fputs("diagnostic", stderr);
    return 7;
}
