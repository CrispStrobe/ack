#include <stdio.h>

int main(int argc, char **argv)
{
    if (argc != 2)
        return 20;
    if (puts(argv[1]) == EOF)
        return 21;
    return 0;
}
