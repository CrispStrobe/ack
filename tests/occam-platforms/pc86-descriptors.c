#include <errno.h>
#include <unistd.h>

int main(void)
{
    char ch;
    if (close(-1) != -1 || errno != EBADF) return 91;
    if (close(3) != -1 || errno != EBADF) return 92;
    if (!isatty(0) || !isatty(1) || !isatty(2)) return 93;
    if (close(0) != 0) return 94;
    if (read(0, &ch, 1) != -1 || errno != EBADF) return 95;
    if (close(0) != -1 || errno != EBADF) return 96;
    if (isatty(0) != 0 || errno != EBADF) return 97;
    if (close(1) != 0) return 98;
    if (write(1, "X", 1) != -1 || errno != EBADF) return 99;
    if (isatty(1) != 0 || errno != EBADF) return 100;
    if (!isatty(2)) return 101;
    if (write(2, "FD passed\n", 10) != 10) return 102;
    return 0;
}
