#include <libgen.h>
#include <stdio.h>
#include <string.h>
int main(void)
{
    char a[] = "/usr/lib/";
    char b[] = "plain";
    if (strcmp(basename(a), "lib") != 0) return 1;
    if (strcmp(dirname(a), "/usr") != 0) return 2;
    if (strcmp(basename(b), "plain") != 0) return 3;
    if (strcmp(dirname(b), ".") != 0) return 4;
    puts("libgen ok");
    return 0;
}
