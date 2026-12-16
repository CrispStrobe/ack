#include <stdio.h>

int main(int argc, char **argv)
{
    int count;
    if (argc != 2)
        return 20;
    count = printf("%d|%*.*s|%02x|%%\n", -17, -6, 3, argv[1], 165);
    if (count < 0) {
        if (ferror(stdout) && !ferror(stderr))
            return 21;
        return 22;
    }
    if (count != 16)
        return 23;
    if (fprintf(stderr, "err:%ld\n", -4294967297L) != 16)
        return 24;
    return 0;
}
