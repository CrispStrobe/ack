#include <stdio.h>

static const long far_offset = 4294967313L;

int main(int argc, char **argv)
{
    FILE *fp;
    fpos_t saved;
    if (argc != 2)
        return 30;
    fp = fopen(argv[1], "rb");
    if (!fp || ftell(fp) != 0 || fgetc(fp) != 'A' || fgetpos(fp, &saved) || saved != 1)
        return 31;
    if (fseek(fp, -1L, SEEK_END) || ftell(fp) != 3 || fgetc(fp) != 'D')
        return 32;
    if (fgetc(fp) != EOF || !feof(fp) || fseek(fp, -2L, SEEK_CUR) || feof(fp) || fgetc(fp) != 'C')
        return 33;
    if (fsetpos(fp, &saved) || fgetc(fp) != 'B')
        return 34;
    if (fseek(fp, far_offset, SEEK_SET) || ftell(fp) != far_offset || fgetc(fp) != EOF || !feof(fp))
        return 35;
    if (fseek(fp, -1L, SEEK_SET) == 0 || !feof(fp) || ftell(fp) != far_offset || ferror(fp))
        return 36;
    rewind(fp);
    if (feof(fp) || ferror(fp) || ftell(fp) != 0 || fgetc(fp) != 'A' || fclose(fp))
        return 37;
    fp = fopen(argv[1], "r+b");
    if (!fp || fgetc(fp) != 'A' || fseek(fp, 0L, SEEK_CUR) || fputc('x', fp) != 'x')
        return 38;
    if (fflush(fp) || fgetc(fp) != 'C' || fclose(fp))
        return 39;
    fp = fopen(argv[1], "ab+");
    if (!fp || fseek(fp, 0L, SEEK_SET) || fputc('!', fp) != '!' || ftell(fp) != 5 || fclose(fp))
        return 40;
    if (fseek(stdin, 0L, SEEK_SET) == 0 || ftell(stdin) != -1L)
        return 41;
    fp = fopen(argv[1], "ab");
    if (!fp || fgetc(fp) != EOF || !ferror(fp) || fseek(fp, 0L, SEEK_SET) || !ferror(fp))
        return 42;
    rewind(fp);
    if (ferror(fp) || fclose(fp))
        return 43;
    return 0;
}
