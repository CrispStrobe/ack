#include <stdio.h>

int main(int argc, char **argv)
{
    FILE *fp;
    int i;
    if (argc != 3)
        return 30;
    if (fopen(argv[2], "rb") || fopen(argv[1], "?"))
        return 31;
    fp = fopen(argv[1], "wb");
    if (!fp || fputc(0x80, fp) != 0x80 || fputc(0, fp) != 0 || fflush(fp) || fclose(fp))
        return 32;
    fp = fopen(argv[1], "ab");
    if (!fp || fputc(0xff, fp) != 0xff || fclose(fp))
        return 33;
    for (i = 0; i < 24; i++) {
        fp = fopen(argv[1], "rb");
        if (!fp || fgetc(fp) != 0x80 || fgetc(fp) != 0 || fgetc(fp) != 0xff ||
            fgetc(fp) != EOF || !feof(fp) || ferror(fp) || fclose(fp))
            return 34;
    }
    return 0;
}
