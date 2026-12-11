#include <stdio.h>

static unsigned char buf[] = {0x11, 0x22, 0x33, 0x44, 0x55, 0x66};

int main(int argc, char **argv)
{
    char line[4];
    if (argc == 2) {
        line[0] = 'X';
        if (fgets(line, 0, stdin) || line[0] != 'X')
            return 29;
        if (fgets(line, 1, stdin) != line || line[0] != 0)
            return 30;
        if (fgets(line, 4, stdin) != line || line[0] != 'a' ||
            line[1] != 'b' || line[2] != 'c' || line[3] != 0)
            return 31;
        if (fgets(line, 4, stdin) != line || line[0] != '\n' || line[1] != 0)
            return 32;
        if (fgets(line, 4, stdin) != line || line[0] != 'z' || line[1] != 0)
            return 33;
        if (fgets(line, 4, stdin) || !feof(stdin) || ferror(stdin))
            return 34;
        return 0;
    }
    if (fread(buf + 1, 0, 3, stdin) != 0 || feof(stdin) || ferror(stdin))
        return 35;
    if (fread(buf + 1, 2, 2, stdin) != 1 || !feof(stdin) || ferror(stdin))
        return 36;
    if (buf[0] != 0x11 || buf[1] != 0x80 || buf[2] != 0 ||
        buf[4] != 0x55 || buf[5] != 0x66)
        return 37;
    if (fwrite(buf + 1, 2, 0, stdout) != 0 || ferror(stdout))
        return 38;
    if (fwrite(buf + 1, 1, 2, stdout) != 2) {
        if (ferror(stdout))
            return 39;
        return 40;
    }
    return 0;
}
