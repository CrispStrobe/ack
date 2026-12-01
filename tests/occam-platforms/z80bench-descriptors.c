#include <errno.h>
#include <unistd.h>

int main(void)
{
    char ch;
    if (close(-1) != -1 || errno != EBADF) return 91;
    if (close(3) != -1 || errno != EBADF) return 92;
    if (isatty(0) != 0 || errno != ENOTTY) return 93;
    if (isatty(1) != 0 || errno != ENOTTY) return 94;
    if (isatty(2) != 0 || errno != ENOTTY) return 95;
    if (isatty(-1) != 0 || errno != EBADF) return 96;
    if (read(0, &ch, 1) != 1 || (unsigned char)ch != 90) return 97;
    if (close(0) != 0) return 98;
    if (read(0, &ch, 1) != -1 || errno != EBADF) return 99;
    if (close(0) != -1 || errno != EBADF) return 100;
    if (isatty(0) != 0 || errno != EBADF) return 101;
    if (close(1) != 0) return 102;
    if (write(1, "X", 1) != -1 || errno != EBADF) return 103;
    if (isatty(1) != 0 || errno != EBADF) return 104;
    if (write(2, "FD passed\n", 10) != 10) return 105;
    return 0;
}
