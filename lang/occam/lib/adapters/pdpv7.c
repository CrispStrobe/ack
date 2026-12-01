/* V7 profile: process channels, output, and seekable regular-file input.
 * V7 has no fcntl/select nonblocking ABI. Reject console/device/pipe input
 * before getc can suspend the cooperative scheduler.
 * V7 stat layout: https://www.tuhs.org/cgi-bin/utree.pl?file=V7/usr/include/sys/stat.h
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "ocm_chan.h"
#include "unixio.h"

extern int fstat(int fd, void *statbuf);
extern int ioctl(int fd, unsigned int request, void *arg);

/* Seven 16-bit fields followed by four 32-bit fields; only mode is read.
 * A word array avoids assuming the compiler host's long/alignment layout. */
typedef unsigned short v7_stat_words[15];
typedef char v7_stat_size[sizeof(v7_stat_words) == 30 ? 1 : -1];
struct v7_sgtty {
    unsigned char ispeed, ospeed, erase, kill;
    unsigned short flags;
};
typedef char v7_sgtty_size[sizeof(struct v7_sgtty) == 6 ? 1 : -1];

static void io_failure(void)
{
    perror("Occam V7 file channel");
    abort();
}

static void unsupported_input(void)
{
    fputs("Occam V7 input requires a seekable regular file\n", stderr);
    abort();
}

int ocm_getc_nowait(FILE *fp)
{
    v7_stat_words status;
    int ch, fd = fileno(fp);
    if (fstat(fd, status) == -1) io_failure();
    if ((status[2] & 0170000) != 0100000) unsupported_input();
    /* V7 anonymous pipes can have a regular-file inode mode. Their FPIPE
     * descriptor still rejects lseek with ESPIPE, before any blocking read. */
    if (lseek(fd, 0L, 1) == -1L) {
        if (errno == ESPIPE) unsupported_input();
        io_failure();
    }
    ch = getc(fp);
    if (ch == EOF && ferror(fp)) io_failure();
    return ch;
}

void ocm_file_mode(FILE *fp, long mode)
{
    struct v7_sgtty tty;
    int fd = fileno(fp);
    if (ioctl(fd, ('t' << 8) | 8, &tty) == -1) {
        if (errno == ENOTTY) return;
        io_failure();
    }
    if (mode == C_F_RAW) {
        tty.flags &= ~(0010 | 0020); /* ECHO and CRMOD */
        tty.flags |= 0040; /* V7 RAW */
    } else {
        tty.flags &= ~0040;
        tty.flags |= 0010 | 0020;
    }
    if (ioctl(fd, ('t' << 8) | 9, &tty) == -1) io_failure();
}
