/* File channels for the maintained EM monitor and Minix sgtty ABIs. */
#include <errno.h>
#include <fcntl.h>
#include <sgtty.h>
#include <stdio.h>
#include <stdlib.h>
#include "ocm_chan.h"
#include "unixio.h"

static void io_failure(void)
{
    perror("Occam file channel");
    abort();
}

int ocm_getc_nowait(FILE *fp)
{
    int fd = fileno(fp);
    int flags, ch, saved_errno;
    flags = fcntl(fd, F_GETFL);
    if (flags == -1) io_failure();
    if (fcntl(fd, F_SETFL, flags | O_NONBLOCK) == -1) io_failure();
    errno = 0;
    ch = getc(fp);
    saved_errno = errno;
    if (fcntl(fd, F_SETFL, flags) == -1) io_failure();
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
    struct sgttyb tty;
    int fd = fileno(fp);
    if (gtty(fd, &tty) == -1) {
        if (errno == ENOTTY) return;
        io_failure();
    }
    if (mode == C_F_TEXT) {
        tty.sg_flags &= ~(RAW | CBREAK);
        tty.sg_flags |= ECHO | CRMOD;
    } else {
        tty.sg_flags &= ~(RAW | ECHO | CRMOD);
        tty.sg_flags |= CBREAK;
    }
#ifdef __minix68k
    /* Minix implements the real TIOCSETP request, but not TIOCSETN. */
    if (ioctl(fd, TIOCSETP, &tty) == -1) io_failure();
#else
    if (ioctl(fd, TIOCSETN, &tty) == -1) io_failure();
#endif
}
