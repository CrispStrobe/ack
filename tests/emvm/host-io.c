/* Independent compact host checks for ABI widths, bounds and fd ownership. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif
#define CHECK(number, expression) do { if (!(expression)) return number; } while (0)

int main(void)
{
    int fd, alias;
    char byte;
    CHECK(10, (fd = open("wide-offset.bin", O_CREAT | O_EXCL | O_RDWR, 0600)) >= 0);
    CHECK(11, lseek(fd, 65536L, 0) == 65536L && write(fd, "Z", 1) == 1);
    CHECK(12, lseek(fd, 0L, 2) == 65537L && lseek(fd, -1L, 1) == 65536L);
    CHECK(13, (alias = dup2(fd, 63)) == 63 && dup2(alias, alias) == alias);
    CHECK(14, read(alias, &byte, 1) == 1);
    CHECK(95, byte == (WRONG_EXPECTATION ? 'X' : 'Z'));
    errno = 0;
    CHECK(15, read(fd, (void *)65535U, 1) == -1 && errno == EFAULT);
    errno = 0;
    CHECK(16, write(fd, (void *)65535U, 1) == -1 && errno == EFAULT);
    errno = 0;
    CHECK(17, open((char *)65535U, O_RDONLY) == -1 && errno == EFAULT);
    errno = 0;
    CHECK(18, read(fd, (void *)0, 32768U) == -1 && errno == EINVAL);
    errno = 0;
    CHECK(19, dup2(fd, 64) == -1 && errno == EBADF);
    CHECK(20, close(fd) == 0 && lseek(alias, 65536L, 0) == 65536L
            && read(alias, &byte, 1) == 1 && byte == 'Z' && close(alias) == 0);
    errno = 0;
    CHECK(21, close(alias) == -1 && errno == EBADF);
    CHECK(22, unlink("wide-offset.bin") == 0);
    errno = 0;
    CHECK(23, open("wide-offset.bin", O_RDONLY) == -1 && errno == ENOENT);
    puts("compact host boundaries: ok");
    return 0;
}
