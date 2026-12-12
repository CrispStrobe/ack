#include <stdio.h>

int main(int argc, char **argv)
{
    FILE *fp;
    if (argc != 2)
        return 30;
    fp = fopen(argv[1], "rb");
    if (!fp || ungetc(0x180, fp) != 0x80 || ungetc('x', fp) != EOF ||
        fgetc(fp) != 0x80 || fgetc(fp) != 'A' || ftell(fp) != 1)
        return 31;
    if (ungetc(EOF, fp) != EOF || ftell(fp) != 1 || feof(fp) || ferror(fp))
        return 32;
    if (ungetc('Q', fp) != 'Q' || ftell(fp) != 0 ||
        fseek(fp, 0L, SEEK_CUR) || fgetc(fp) != 'A')
        return 33;
    if (fgetc(fp) != 'B' || fgetc(fp) != EOF || !feof(fp) || ferror(fp))
        return 34;
    if (ungetc(0, fp) != 0 || feof(fp) || ftell(fp) != 1 ||
        fgetc(fp) != 0 || fgetc(fp) != EOF || !feof(fp))
        return 35;
    rewind(fp);
    if (fgetc(fp) != 'A' || ferror(fp) || fclose(fp))
        return 36;
    if (ungetc('x', stdout) != EOF || ferror(stdout))
        return 37;
    return 0;
}
