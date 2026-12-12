#include <stdio.h>
#include <stdlib.h>

static char out_buffer[8];

static void done(void) { fputc('!', stdout); }

int main(int argc, char **argv)
{
    FILE *fp, *reader;
    if (argc == 3) {
        if (setvbuf(stdout, out_buffer, _IOFBF, sizeof(out_buffer)) ||
            fputs("pending", stdout) == EOF || ferror(stdout))
            return 38;
        if (fflush(stdout) != EOF || !ferror(stdout))
            return 39;
        return 24;
    }
    if (argc != 2)
        return 30;
    if (setvbuf(stdout, out_buffer, _IOFBF, sizeof(out_buffer)) || atexit(done))
        return 31;
    fp = fopen(argv[1], "w+b");
    if (!fp || setvbuf(fp, NULL, _IOFBF, 4))
        return 32;
    if (fputs("abc", fp) == EOF || ftell(fp) != 3)
        return 33;
    reader = fopen(argv[1], "rb");
    if (!reader || fgetc(reader) != EOF || !feof(reader) || fflush(NULL))
        return 34;
    if (fseek(reader, 0L, SEEK_SET) || fgetc(reader) != 'a' || fclose(reader))
        return 35;
    if (fseek(fp, 0L, SEEK_SET) || fgetc(fp) != 'a' || ftell(fp) != 1 ||
        fseek(fp, 0L, SEEK_CUR) || fputc('X', fp) != 'X' || fclose(fp))
        return 36;
    if (fputs("done", stdout) == EOF)
        return 37;
    fp = fopen(argv[1], "ab");
    if (!fp || setvbuf(fp, NULL, _IOLBF, 4) || fputc('L', fp) != 'L')
        return 40;
    reader = fopen(argv[1], "rb");
    if (!reader || fseek(reader, 0L, SEEK_END) || ftell(reader) != 3)
        return 41;
    if (fputc('\n', fp) != '\n' || fgetc(reader) != 'L' || fgetc(reader) != '\n' ||
        fclose(reader) || fclose(fp))
        return 42;
    return 23;
}
