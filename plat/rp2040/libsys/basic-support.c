#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <unistd.h>

extern char _end; /* __end in the linker, after initialized data and BSS. */
static unsigned long heap_break;

void *sbrk(int increment)
{
    const unsigned long base = (unsigned long)&_end;
    /* Keep 16 KiB below the initial stack pointer for stack growth. */
    const unsigned long limit = 0x2003c000UL;
    unsigned long old;
    if (!heap_break)
        heap_break = base;
    old = heap_break;
    if (increment < 0 || old > limit || (unsigned long)increment > limit - old) {
        errno = ENOMEM;
        return (void *)-1;
    }
    heap_break += (unsigned long)increment;
    return (void *)old;
}

/* This target has a UART console and no filesystem or OS signals. */
int open(const char *name, int flags, ...)
{
    (void)name;
    (void)flags;
    errno = ENOENT;
    return -1;
}

int creat(const char *name, mode_t mode)
{
    (void)name;
    (void)mode;
    errno = ENOENT;
    return -1;
}

void (*signal(int sig, void (*handler)(int)))(int)
{
    (void)sig;
    (void)handler;
    errno = EINVAL;
    return SIG_ERR;
}
