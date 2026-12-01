/* File channels for 32-bit Darwin (osx386 and osxppc).
 * Constants and termios layout follow Apple XNU xnu-792:
 * bsd/sys/{termios,ttycom,ioccom,fcntl,errno}.h and kern/syscalls.master.
 * In particular Darwin EAGAIN is 35, not the common ACK errno.h value 11.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include "ocm_chan.h"
#include "unixio.h"

#if !defined(__osx386) && !defined(__osxppc)
#error This channel adapter requires the 32-bit Darwin syscall ABI.
#endif

enum { OCM_EAGAIN = 35, OCM_EINTR = 4, OCM_ENOTTY = 25,
       OCM_ECHO = 8, OCM_ICANON = 0x100, OCM_ICRNL = 0x100,
       OCM_OPOST = 1, OCM_ONLCR = 2, OCM_VMIN = 16, OCM_VTIME = 17 };
#define OCM_TIOCGETA 0x402c7413UL
#define OCM_TIOCSETA 0x802c7414UL

struct ocm_darwin_termios {
    unsigned long iflag, oflag, cflag, lflag;
    unsigned char cc[20];
    long ispeed, ospeed;
};
typedef char termios_layout_check[
    sizeof(struct ocm_darwin_termios) == 44 ? 1 : -1];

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
    flags = fcntl(fd, F_GETFL, 0);
    if (flags == -1) io_failure();
    if (fcntl(fd, F_SETFL, flags | O_NONBLOCK) == -1) io_failure();
    errno = 0;
    ch = getc(fp);
    saved_errno = errno;
    if (fcntl(fd, F_SETFL, flags) == -1) io_failure();
    if (ch == EOF && (saved_errno == OCM_EAGAIN || saved_errno == OCM_EINTR)) {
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
    struct ocm_darwin_termios tty;
    int fd = fileno(fp);
    if (ioctl(fd, OCM_TIOCGETA, &tty) == -1) {
        if (errno == OCM_ENOTTY) return;
        io_failure();
    }
    if (mode == C_F_TEXT) {
        tty.lflag |= OCM_ICANON | OCM_ECHO;
        tty.iflag |= OCM_ICRNL;
        tty.oflag |= OCM_OPOST | OCM_ONLCR;
    } else {
        /* Occam RAW is cbreak: retain ISIG and unrelated terminal settings. */
        tty.lflag &= ~(OCM_ICANON | OCM_ECHO);
        tty.iflag &= ~OCM_ICRNL;
        tty.oflag &= ~OCM_ONLCR;
        tty.cc[OCM_VTIME] = 0;
        tty.cc[OCM_VMIN] = 1;
    }
    if (ioctl(fd, OCM_TIOCSETA, &tty) == -1) io_failure();
}
