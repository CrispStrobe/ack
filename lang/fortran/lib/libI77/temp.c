/* Temporary files for the restored ACK Fortran runtime. */
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>

/* The caller supplies 16 bytes, owns the returned descriptor, and removes
 * the file. Exclusive creation both avoids mktemp's race and works on targets
 * that implement open() but do not expose the historical access() syscall. */
int f77_temp(char *name)
{
#if !defined(__ACK) || defined(__linux386) || defined(__linux68k) \
    || defined(__linuxppc) || defined(__linuxmips) || defined(__osx386) \
    || defined(__osxppc) || defined(__minix68k)
    static unsigned serial;
    unsigned attempt;
    unsigned pid = (unsigned)getpid();
    int fd;
    for (attempt = 0; attempt < 256; attempt++) {
        sprintf(name, "f%04x%04x.tmp", pid & 65535U, serial++ & 65535U);
        fd = open(name, O_CREAT | O_EXCL | O_RDWR, 0600);
        if (fd >= 0 || errno != EEXIST) return fd;
    }
    errno = EEXIST;
    return -1;
#else
    /* No exclusive-create contract has been qualified for these systems.
     * Console and ordinary named-file operations do not require this path. */
    (void)name;
    errno = EINVAL;
    return -1;
#endif
}
