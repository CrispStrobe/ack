/* Independent guest observations for the native MINIX68K C pilot.
 * These exercise actual target libc/traps. The harness must recognize the
 * specified result, rather than accepting any unsuccessful host process.
 */
#include <unistd.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>

#ifndef CONTROL_KIND
#error CONTROL_KIND is required
#endif

int main(void)
{
#if CONTROL_KIND == 0
    return write(1, "OK\n", 3) == 3 ? 0 : 99;
#elif CONTROL_KIND == 1
    if (write(1, "OK\n", 3) != 3)
        return 99;
    return 7;
#elif CONTROL_KIND == 2
    return write(1, "WRONG\n", 6) == 6 ? 0 : 99;
#elif CONTROL_KIND == 3
    if (write(1, "OK\n", 3) != 3 || write(2, "ERR\n", 4) != 4)
        return 99;
    return 0;
#elif CONTROL_KIND == 4
    if (write(1, "LOOP\n", 5) != 5)
        return 99;
    for (;;)
        ;
#elif CONTROL_KIND == 5
    *(volatile unsigned long*)0x00fffffeUL = 0x12345678UL;
    return 0;
#elif CONTROL_KIND == 6
    return getpid(); /* MM GETPID=20 is outside the pilot ABI. */
#elif CONTROL_KIND == 7
    if (lseek(1, 0L, SEEK_CUR) != -1L || errno != ESPIPE)
        return 80;
    if (close(0) != 0 || close(0) != -1 || errno != EBADF)
        return 81;
    if (close(7) != -1 || errno != EBADF)
        return 82;
    if (write(1, "OK\n", 3) != 3 || close(1) != 0)
        return 83;
    if (write(1, "WRONG\n", 6) != -1 || errno != EBADF)
        return 84;
    if (lseek(1, 0L, SEEK_CUR) != -1L || errno != EBADF)
        return 88;
    if (close(2) != 0 || write(2, "WRONG\n", 6) != -1 || errno != EBADF)
        return 85;
    return 0;
#elif CONTROL_KIND == 8
    errno = 0;
    if (signal(SIGINT, SIG_IGN) != SIG_ERR || errno != ENOSYS)
        return 86;
    return write(1, "OK\n", 3) == 3 ? 0 : 87;
#else
#error Unknown CONTROL_KIND
#endif
}
