/* Linux/i386 file-channel adapter. The constants and layout below are the
 * Linux UAPI termbits and fcntl ABI, not a host libc termios structure.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"

#ifndef __linux386
#error This channel adapter requires the Linux/i386 syscall ABI.
#endif

enum { OCM_F_GETFL = 3, OCM_F_SETFL = 4, OCM_O_NONBLOCK = 04000 };

struct ocm_kernel_termios {
    unsigned int iflag, oflag, cflag, lflag;
    unsigned char line, cc[19];
};
typedef char termios_layout_check[sizeof(struct ocm_kernel_termios) == 36 ? 1 : -1];

extern int ioctl(int fd, unsigned long request, void *argp);

static void io_failure(void)
{
    perror("Occam file channel");
    abort();
}

int ocm_getc_nowait(FILE *fp)
{
    int fd = fileno(fp);
    int flags, ch, saved_errno;

    flags = (int)_syscall(__NR_fcntl, fd, OCM_F_GETFL, 0);
    if (flags == -1) io_failure();
    if ((int)_syscall(__NR_fcntl, fd, OCM_F_SETFL,
            flags | OCM_O_NONBLOCK) == -1) io_failure();
    errno = 0;
    ch = getc(fp);
    saved_errno = errno;
    if ((int)_syscall(__NR_fcntl, fd, OCM_F_SETFL, flags) == -1)
        io_failure();
    if (ch == EOF && (saved_errno == EAGAIN || saved_errno == EINTR)) {
        clearerr(fp);
        return OCM_NOT_READY;
    }
    if (ch == EOF && ferror(fp)) {
        errno = saved_errno;
        io_failure();
    }
    return ch;
}

void ocm_file_mode(FILE *fp, long mode)
{
    struct ocm_kernel_termios tty;
    int fd = fileno(fp);

    if (ioctl(fd, TCGETS, &tty) == -1) {
        if (errno == ENOTTY) return; /* File and pipe channels have no mode. */
        io_failure();
    }
    if (mode == C_F_TEXT) {
        tty.lflag |= 0x00002 | 0x00008; /* ICANON, ECHO */
        tty.iflag |= 0x00100; /* ICRNL */
        tty.oflag |= 0x00001 | 0x00004; /* OPOST, ONLCR */
    } else {
        /* Occam RAW historically means cbreak, retaining signal handling. */
        tty.lflag &= ~(0x00002 | 0x00008);
        tty.iflag &= ~0x00100;
        tty.oflag &= ~0x00004;
        tty.cc[5] = 0; /* VTIME */
        tty.cc[6] = 1; /* VMIN */
    }
    if (ioctl(fd, TCSETS, &tty) == -1) io_failure();
}
