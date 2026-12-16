#include <stdio.h>

int main(int argc, char **argv)
{
    if (argc == 2) {
        if (getchar() != EOF || (feof)(stdin) || !(ferror)(stdin))
            return 20;
        (clearerr)(stdin);
        if ((feof)(stdin) || (ferror)(stdin))
            return 21;
        if (fgetc(stdin) != EOF || !(ferror)(stdin))
            return 22;
        return 0;
    }
    if (getchar() != 0x80 || (getchar)() != 0 || fgetc(stdin) != 0xff)
        return 23;
    if ((feof)(stdin) || (ferror)(stdin))
        return 24;
    if (fgetc(stdin) != EOF || !(feof)(stdin) || (ferror)(stdin))
        return 25;
    (clearerr)(stdin);
    if ((feof)(stdin) || (ferror)(stdin))
        return 26;
    if ((getchar)() != EOF || !(feof)(stdin) || (ferror)(stdin))
        return 27;
    return 0;
}
