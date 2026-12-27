/* Run on an i386 Linux kernel with procfs mounted. */
#include <signal.h>
#include <unistd.h>

static volatile int initialized = 41;
static volatile sig_atomic_t caught;
static volatile char zeros[8193];

static void handler(int signum)
{
    caught = signum;
}

int main(void)
{
    char buffer[512];
    int fd, n;

    if (initialized != 41 || zeros[0] || zeros[8192] || caught)
        return 1;
    zeros[8192] = ++initialized;
    if (zeros[8192] != 42)
        return 2;

    fd = open("/proc/self/maps", O_RDONLY);
    if (fd < 0)
        return 3;
    while ((n = read(fd, buffer, sizeof(buffer))) > 0) {
        if (write(1, buffer, n) != n)
            return 4;
    }
    if (n < 0 || close(fd) != 0)
        return 5;

    if (signal(SIGUSR1, handler) == SIG_ERR || kill(getpid(), SIGUSR1) != 0)
        return 6;
    return caught == SIGUSR1 ? 0 : 7;
}
