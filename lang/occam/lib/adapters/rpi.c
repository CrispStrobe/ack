/* VideoCore UART channels use the target's real status and terminal state.
 * FILE buffers are checked before polling so unread buffered bytes never
 * wait for a second hardware byte. This target has only console descriptors. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <termios.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"

static void io_failure(void)
{
    perror("Occam file channel");
    abort();
}

static int console_descriptor(FILE *fp)
{
    int fd = fileno(fp);
    if (fd < 0 || fd > 2) {
        errno = EBADF;
        io_failure();
    }
    return fd;
}

int ocm_getc_nowait(FILE *fp)
{
    int ch;
    console_descriptor(fp);
    if (fp->_count <= 0) {
        if (ferror(fp)) io_failure();
        if (feof(fp)) return EOF;
        if (!_sys_rawpoll()) return OCM_NOT_READY;
    }
    ch = getc(fp);
    if (ch == EOF && ferror(fp)) io_failure();
    return ch;
}

void ocm_file_mode(FILE *fp, long mode)
{
    struct termios tty;
    int fd = console_descriptor(fp);

    /* Finish buffered output using the mode in which it was written. */
    if (fflush(stdout) == EOF || fflush(stderr) == EOF) io_failure();
    if (tcgetattr(fd, &tty) == -1) io_failure();
    if (mode == C_F_TEXT) {
        tty.c_iflag |= INLCR;
        tty.c_oflag |= ONLCR;
        tty.c_lflag |= ECHO;
    } else {
        tty.c_iflag &= ~INLCR;
        tty.c_oflag &= ~ONLCR;
        tty.c_lflag &= ~ECHO;
    }
    if (tcsetattr(fd, TCSANOW, &tty) == -1) io_failure();
}
