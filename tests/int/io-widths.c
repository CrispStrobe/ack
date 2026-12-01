#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

#if _EM_PSIZE == 2
#define ROWS 4
#define COLUMNS 1024
#else
#define ROWS 70
#define COLUMNS 1000
#endif
#define LENGTH ((size_t)ROWS * COLUMNS)

static unsigned char buffer[ROWS][COLUMNS];

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

int main(void)
{
    unsigned char *p = (unsigned char *)&buffer;
    size_t i;
    ssize_t count;
    int input, output;

    input = open("input.bin", O_RDONLY);
    if (input < 0) goto failed;
    count = read(input, p, LENGTH);
    if (count != (ssize_t)LENGTH) goto failed;
    for (i = 0; i < LENGTH; ++i) {
        unsigned char expected = (unsigned char)((i * 29UL + 7) & 255);
        if (WRONG_EXPECTATION && i == LENGTH - 1) expected ^= 1;
        if (p[i] != expected) {
            if (WRONG_EXPECTATION && i == LENGTH - 1) goto rejected_oracle;
            goto failed;
        }
    }
    if (read(input, p, 1) != 0 || close(input) != 0) goto failed;
    output = creat("output.bin", 0600);
    if (output < 0) goto failed;
    count = write(output, p, LENGTH);
    if (count != (ssize_t)LENGTH) goto failed;
    if (write(output, p, 0) != 0 || close(output) != 0) goto failed;
    errno = 0;
    if (read(-1, p, 1) != (ssize_t)-1 || errno != EBADF) goto failed;
    errno = 0;
    if (write(-1, p, 1) != (ssize_t)-1 || errno != EBADF) goto failed;
    puts("EM IO widths: passed");
    return 0;
failed:
    puts("EM IO widths: failed");
    return 2;
rejected_oracle:
    puts("EM IO widths: rejected wrong expectation");
    return 1;
}
