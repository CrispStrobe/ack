#include <stdio.h>

int main(int argc, char **argv)
{
    if ((ferror)(stdout) || (ferror)(stderr))
        return 20;
    if (argc == 2) {
        if (fputs("not written", stdout) != EOF || !(ferror)(stdout))
            return 21;
        if ((ferror)(stderr) || fputs("stderr still works\n", stderr) == EOF)
            return 22;
        (clearerr)(stdout);
        if ((ferror)(stdout))
            return 23;
        if (fputc('x', stdout) != EOF || !(ferror)(stdout))
            return 24;
        return 0;
    }
    if (fputs("out:", stdout) == EOF || fputc(0x80, stdout) != 0x80)
        return 25;
    if (fputc(0, stdout) != 0 || fputc('\n', stdout) != '\n')
        return 26;
    if (fputs("err:\n", stderr) == EOF || (ferror)(stdout) || (ferror)(stderr))
        return 27;
    return 0;
}
