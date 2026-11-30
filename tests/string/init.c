#include <stdio.h>
#include <string.h>

int main(void)
{
    char a[] = "a";
    char b[] = "/";
    char c[] = "/x";
    char d[] = "ab";

    if (strcmp(a, "a") != 0) return 1;
    if (strcmp(b, "/") != 0) return 2;
    if (strcmp(c, "/x") != 0) return 3;
    if (strcmp(d, "ab") != 0) return 4;
    puts("string init ok");
    return 0;
}
