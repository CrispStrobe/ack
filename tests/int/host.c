/* Full-EM host control: argv, binary files, seeking, 64-bit reals and longs. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    static const char bytes[] = {'A', 0, 'B', '\n'};
    char copy[sizeof(bytes)];
    FILE *stream;
    double value;
    volatile double fraction = 1.25;
    volatile long minimum = -2147483647L - 1L;
    volatile unsigned long maximum = 4294967295UL;

    if (argc != 3 || strcmp(argv[1], "marker") != 0)
        return 10;
    value = fraction * 2.5 + 0.25;
    if (value != 3.375 || (long)value != 3L)
        return 11;
    if (minimum / 2L != -1073741824L || maximum / 2UL != 2147483647UL)
        return 12;
    stream = fopen(argv[2], "w+b");
    if (!stream)
        return 13;
    if (fwrite(bytes, 1, sizeof(bytes), stream) != sizeof(bytes)
        || fflush(stream) != 0 || ftell(stream) != sizeof(bytes)
        || fseek(stream, 0L, SEEK_SET) != 0
        || fread(copy, 1, sizeof(copy), stream) != sizeof(copy)
        || memcmp(copy, bytes, sizeof(bytes)) != 0 || fclose(stream) != 0)
        return 14;
    printf("argv=%s\nfile=4 bytes\ndouble=%.3f\nsigned=%ld\nunsigned=%lu\n",
           argv[1], value, minimum, maximum);
    return 0;
}
