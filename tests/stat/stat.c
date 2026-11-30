#include <stdio.h>
#include <sys/stat.h>

int main(void)
{
    struct stat s;

    if (stat("/etc/hostname", &s) != 0) {
        perror("stat");
        return 1;
    }
    if (!S_ISREG(s.st_mode) || s.st_size <= 0) {
        fprintf(stderr, "bad stat: mode=%o size=%ld\n", s.st_mode, s.st_size);
        return 2;
    }
    puts("stat ok");
    return 0;
}
