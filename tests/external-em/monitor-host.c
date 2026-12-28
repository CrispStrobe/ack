#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/times.h>
#include <time.h>
#include <unistd.h>

/* Run with -T123456 and pass "windows" as a guest argument on Windows. */
int main(int argc, char **argv)
{
    char bytes[] = {0, 13, 10, 26, 10};
    char readback[sizeof bytes];
    int fd[2], pid, status;
    struct tms ticks;
    int windows = argc > 1 && strcmp(argv[1], "windows") == 0;

    if (!getpid() || time(0) != 123)
        return 1;
    if (pipe(fd) || dup2(fd[1], 40) != 40)
        return 2;
    if (write(40, bytes, sizeof bytes) != sizeof bytes || close(40) || close(fd[1]))
        return 3;
    if (read(fd[0], readback, sizeof readback) != sizeof readback ||
        memcmp(bytes, readback, sizeof bytes))
        return 4;
    if (read(fd[0], readback, 1) || close(fd[0]))
        return 5;
    if (read(fd[0], readback, 1) != -1 || errno != EBADF)
        return 6;

    memset(&ticks, 255, sizeof ticks);
    times(&ticks);
    if (ticks.tms_utime == (clock_t)-1 || ticks.tms_stime == (clock_t)-1 ||
        ticks.tms_cutime != 0 || ticks.tms_cstime != 0)
        return 7;

    pid = fork();
    if (windows) {
        if (pid != -1 || errno != EINVAL)
            return 8;
        if (wait(&status) != -1 || errno != ECHILD)
            return 9;
    } else {
        if (pid == 0)
            _exit(23);
        if (pid == -1 || wait(&status) != pid || status != 23 * 256)
            return 10;
    }
    puts("monitor controls passed");
    return 0;
}
