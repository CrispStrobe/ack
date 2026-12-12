#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    int n, count;
    unsigned int short_field;
    long signed_value;
    unsigned long wide;
    char text[6], c;
    char *end;
    FILE *fp;
    if (argc != 2)
        return 30;
    if (sscanf(" 017 -4294967297 abcDEF", "%i %ld %3[a-z]%n%c",
               &n, &signed_value, text, &count, &c) != 4)
        return 31;
    if (n != 15 || signed_value != -4294967297L || text[0] != 'a' ||
        text[1] != 'b' || text[2] != 'c' || text[3] != 0 || count != 20 || c != 'D')
        return 32;
    if (sscanf("", "%d", &n) != EOF || sscanf("x", "%d", &n) != 0)
        return 33;
    errno = 0;
    wide = strtoul("18446744073709551616!", &end, 10);
    if (wide != ULONG_MAX || errno != ERANGE || *end != '!')
        return 34;
    if (scanf("%2u", &short_field) != 1 || short_field != 12 || getchar() != '3')
        return 35;
    if (scanf("%d", &n) != 0 || getchar() != 'x' || scanf("%d", &n) != EOF)
        return 36;
    fp = fopen(argv[1], "rb");
    if (!fp || fscanf(fp, "%*d %lx %5s", &wide, text) != 2 ||
        wide != 0xf123456789abcdefUL || text[0] != 'r' || text[4] != 'r' ||
        text[5] != 0 || fgetc(fp) != '!' || fclose(fp))
        return 37;
    return 0;
}
