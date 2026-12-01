#include <errno.h>
#include <stdio.h>
#include <unistd.h>

int main(void)
{
    static const long offsets[] = {0L, 1L, -1L, 2147483647L, -2147483647L - 1L};
    int fd, index, whence, checks = 0;
    for (fd = -1; fd <= 3; ++fd)
        for (index = 0; index < 5; ++index)
            for (whence = 0; whence < 3; ++whence)
            {
                long result;
                errno = 0;
                result = lseek(fd, offsets[index], whence);
                if (result != -1L || errno != (fd >= 0 && fd <= 2 ? ESPIPE : EBADF))
                    return 1;
                ++checks;
            }
    if (checks != 75) return 2;
    puts("EM console seek limits: 75 checks passed");
    return 0;
}
