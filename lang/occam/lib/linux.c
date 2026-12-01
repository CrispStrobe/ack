/* Linux file-channel adapter. The constants and layouts below follow the
 * target Linux UAPI termbits, ioctl and fcntl ABI, not host libc structures.
 * Source: Linux v6.12 include/uapi/asm-generic and arch/{mips,powerpc}/include/uapi/asm.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"

enum { OCM_F_GETFL = 3, OCM_F_SETFL = 4,
       OCM_ECHO = 0x00008, OCM_ICRNL = 0x00100, OCM_OPOST = 0x00001 };

#if defined(__linux386) || defined(__linux68k)
enum { OCM_O_NONBLOCK = 04000, OCM_TCGETS = 0x5401, OCM_TCSETS = 0x5402,
       OCM_ICANON = 0x00002, OCM_ONLCR = 0x00004, OCM_VTIME = 5, OCM_VMIN = 6,
       OCM_TERMIOS_SIZE = 36 };
struct ocm_kernel_termios {
    unsigned int iflag, oflag, cflag, lflag;
    unsigned char line, cc[19];
};
#elif defined(__linuxmips)
enum { OCM_O_NONBLOCK = 0x0080, OCM_TCGETS = 0x540d, OCM_TCSETS = 0x540e,
       OCM_ICANON = 0x00002, OCM_ONLCR = 0x00004, OCM_VTIME = 5, OCM_VMIN = 4,
       OCM_TERMIOS_SIZE = 40 };
struct ocm_kernel_termios {
    unsigned int iflag, oflag, cflag, lflag;
    unsigned char line, cc[23];
};
#elif defined(__linuxppc)
enum { OCM_O_NONBLOCK = 04000, OCM_ICANON = 0x00100, OCM_ONLCR = 0x00002,
       OCM_VTIME = 7, OCM_VMIN = 5, OCM_TERMIOS_SIZE = 44 };
#define OCM_TCGETS 0x402c7413UL
#define OCM_TCSETS 0x802c7414UL
struct ocm_kernel_termios {
    unsigned int iflag, oflag, cflag, lflag;
    unsigned char cc[19], line;
    unsigned int ispeed, ospeed;
};
#else
#error This channel adapter requires a supported Linux syscall ABI.
#endif
typedef char termios_layout_check[
    sizeof(struct ocm_kernel_termios) == OCM_TERMIOS_SIZE ? 1 : -1];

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

    if (ioctl(fd, OCM_TCGETS, &tty) == -1) {
        if (errno == ENOTTY) return; /* File and pipe channels have no mode. */
        io_failure();
    }
    if (mode == C_F_TEXT) {
        tty.lflag |= OCM_ICANON | OCM_ECHO;
        tty.iflag |= OCM_ICRNL;
        tty.oflag |= OCM_OPOST | OCM_ONLCR;
    } else {
        /* Occam RAW historically means cbreak, retaining signal handling. */
        tty.lflag &= ~(OCM_ICANON | OCM_ECHO);
        tty.iflag &= ~OCM_ICRNL;
        tty.oflag &= ~OCM_ONLCR;
        tty.cc[OCM_VTIME] = 0;
        tty.cc[OCM_VMIN] = 1;
    }
    if (ioctl(fd, OCM_TCSETS, &tty) == -1) io_failure();
}
