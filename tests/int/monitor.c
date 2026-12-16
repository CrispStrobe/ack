/* Exercise real EM file status, host errno translation, pipes and sgtty errors. */
#include <errno.h>
#include <fcntl.h>
#include <sgtty.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif
#define CHECK(number, expression) do { if (!(expression)) return number; } while (0)
extern int _em_fcntl(int, int, int);
extern int legacy_open(const char *, int);

int main(void)
{
    int fd, alias, flags, descriptors[2];
    char bytes[5];
    struct sgttyb tty;

    CHECK(10, (fd = creat("monitor.bin", 0600)) >= 0);
    CHECK(11, close(fd) == 0 && (fd = open("monitor.bin", O_RDWR)) >= 0);
    CHECK(12, (flags = fcntl(fd, F_GETFL)) == O_RDWR);
    CHECK(13, (alias = dup(fd)) >= 0);
    CHECK(14, fcntl(fd, F_SETFL, flags | O_APPEND | O_NONBLOCK) == 0);
    CHECK(15, fcntl(alias, F_GETFL) == (flags | O_APPEND | O_NONBLOCK));
    CHECK(16, write(fd, "A", 1) == 1 && lseek(fd, 0L, 0) == 0L
            && write(alias, "B", 1) == 1);
    CHECK(17, fcntl(alias, F_SETFL, flags) == 0 && fcntl(fd, F_GETFL) == flags);
    CHECK(18, lseek(fd, 0L, 0) == 0L && write(fd, "C", 1) == 1
            && lseek(fd, 0L, 0) == 0L && read(fd, bytes, 2) == 2);
    CHECK(71, memcmp(bytes, WRONG_EXPECTATION ? "AB" : "CB", 2) == 0);
    errno = 0;
    CHECK(19, fcntl(fd, F_SETFL, flags | 0x4000) == -1 && errno == EINVAL
            && fcntl(fd, F_GETFL) == flags);
    errno = 0;
    CHECK(20, _em_fcntl(fd, 99, 0) == -1 && errno == EINVAL);
    errno = 0;
    CHECK(21, ioctl(fd, TIOCGETP, &tty) == -1 && errno == ENOTTY);
    CHECK(22, close(alias) == 0 && close(fd) == 0);
    errno = 0;
    CHECK(23, fcntl(fd, F_GETFL) == -1 && errno == EBADF);
    errno = 0;
    CHECK(24, open("monitor-does-not-exist", O_RDONLY) == -1 && errno == ENOENT);
    errno = 0;
    CHECK(25, read(-1, bytes, 1) == -1 && errno == EBADF);

    CHECK(26, pipe(descriptors) == 0);
    CHECK(27, fcntl(descriptors[0], F_SETFL, O_NONBLOCK) == 0);
    errno = 0;
    CHECK(28, read(descriptors[0], bytes, 1) == -1 && errno == EAGAIN);
    CHECK(29, write(descriptors[1], "Q", 1) == 1);
#ifdef CHECK_READ_DESTINATION
    /* The all-ones value is outside both full EM address spaces. The rejected
     * request must leave Q queued on the nonblocking pipe. */
    errno = 0;
    CHECK(42, read(descriptors[0], (void *)(uintptr_t)UINTPTR_MAX, 1) == -1
            && errno == EFAULT);
#endif
    CHECK(43, read(descriptors[0], bytes, 1) == 1 && bytes[0] == 'Q');
#ifdef CHECK_READ_DESTINATION
    CHECK(44, write(descriptors[1], "Y", 1) == 1
            && read(descriptors[0], (void *)(uintptr_t)UINTPTR_MAX, 0) == 0
            && read(descriptors[0], bytes, 1) == 1 && bytes[0] == 'Y');
#endif
    CHECK(30, fcntl(descriptors[0], F_SETFL, 0) == 0
            && fcntl(descriptors[0], F_GETFL) == O_RDONLY);
    CHECK(31, (alias = dup(descriptors[1])) >= 0 && close(descriptors[1]) == 0);
    CHECK(32, fcntl(descriptors[0], F_SETFL, O_NONBLOCK) == 0);
    errno = 0;
    CHECK(33, read(descriptors[0], bytes, 1) == -1 && errno == EAGAIN);
    CHECK(34, close(alias) == 0 && read(descriptors[0], bytes, 1) == 0
            && close(descriptors[0]) == 0);

    CHECK(35, (fd = open("exclusive.bin", O_CREAT | O_EXCL | O_RDWR, 0640)) >= 0);
    CHECK(36, write(fd, "guard", 5) == 5 && close(fd) == 0);
    errno = 0;
    CHECK(37, open("exclusive.bin", O_CREAT | O_EXCL | O_TRUNC | O_RDWR, 0600) == -1
            && errno == EEXIST);
    CHECK(38, (fd = open("exclusive.bin", O_RDONLY)) >= 0
            && read(fd, bytes, 5) == 5 && memcmp(bytes, "guard", 5) == 0
            && close(fd) == 0);
    errno = 0;
    CHECK(39, open("exclusive.bin", O_RDONLY | 0x4000) == -1 && errno == EINVAL);
    CHECK(40, (fd = legacy_open("exclusive.bin", 0)) >= 0
            && read(fd, bytes, 5) == 5 && memcmp(bytes, "guard", 5) == 0
            && close(fd) == 0);
    errno = 0;
    CHECK(41, legacy_open("exclusive.bin", O_CREAT | O_RDWR) == -1 && errno == EINVAL);
    puts("monitor flags, errors and pipe: ok");
    return 0;
}
