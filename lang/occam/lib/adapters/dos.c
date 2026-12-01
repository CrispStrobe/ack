/* File channels for DOS real mode and 32-bit DPMI.
 *
 * Microsoft MS-DOS Encyclopedia, INT 21h 4400/4401/4406:
 * https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/
 * Device bit 7 distinguishes files, bit 5 selects raw input, and input
 * status is 00/ff. Carry is an error, never a successful not-ready result.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"
#include "dos.h"

enum { DOS_DEVICE = 0x80, DOS_RAW = 0x20, DOS_NULL = 4, DOS_CONSOLE = 3 };

/* CON is one physical input stream, even through separate file handles.
 * A cooked DOS read may block for a whole line after 4406 reports a key.
 * Collect the line one ready byte at a time so an ALT can keep scheduling.
 * The bounded editor supports CR, backspace, line erase and text EOF.
 */
static unsigned char line[128];
static unsigned int used, next;
static int complete, text_eof;
static int echo_fd = -1;

static void io_failure(void)
{
    perror("Occam file channel");
    abort();
}

static void echo(const char *text, int count)
{
    if (echo_fd < 0) {
        echo_fd = open("CON", O_WRONLY | O_BINARY);
        if (echo_fd < 0) io_failure();
    }
    if (_sys_rawwrite(echo_fd, text, count) != count) io_failure();
}

static int console_byte(FILE *fp, int fd, int info)
{
    unsigned char ch;
    int count, saved_errno;

    if (next < used && (complete || (info & DOS_RAW))) {
        ch = line[next++];
        if (next == used) used = next = complete = 0;
        return ch;
    }
    if (text_eof && !(info & DOS_RAW)) {
        fp->_flags |= _IOEOF;
        return EOF;
    }
    count = ocm_dos_ready(fd);
    if (count < 0) io_failure();
    if (!count) return OCM_NOT_READY;

    /* A one-byte raw read cannot wait for the rest of a cooked line.
     * Restore the native handle mode before returning to another process. */
    if (!(info & DOS_RAW) && ocm_dos_setinfo(fd, info | DOS_RAW) < 0)
        io_failure();
    count = _sys_rawread(fd, (char *)&ch, 1);
    saved_errno = errno;
    if (!(info & DOS_RAW) && ocm_dos_setinfo(fd, info) < 0)
        io_failure();
    if (count < 0) { errno = saved_errno; io_failure(); }
    if (!count) { fp->_flags |= _IOEOF; return EOF; }
    if (info & DOS_RAW) return ch;

    if (ch == 26) {
        text_eof = 1;
        if (used) complete = 1;
        else { fp->_flags |= _IOEOF; return EOF; }
    } else if (ch == '\r' || ch == '\n') {
        line[used++] = '\n';
        complete = 1;
        echo("\r\n", 2);
    } else if (ch == '\b' || ch == 127) {
        if (used) { --used; echo("\b \b", 3); }
    } else if (ch == 21 || ch == 27) {
        while (used) { --used; echo("\b \b", 3); }
    } else if (used < sizeof(line) - 1) {
        line[used++] = ch;
        echo((char *)&ch, 1);
    } else {
        echo("\007", 1);
    }
    if (complete) {
        ch = line[next++];
        if (next == used) used = next = complete = 0;
        return ch;
    }
    return OCM_NOT_READY;
}

int ocm_getc_nowait(FILE *fp)
{
    int fd = fileno(fp), info, ready, ch;
    unsigned char byte;
    if (feof(fp)) return EOF;
    if (!(fp->_flags & _IOREAD) || (fp->_flags & _IOWRITING)) {
        errno = EBADF;
        io_failure();
    }
    if (fp->_count > 0) return getc(fp);
    info = ocm_dos_getinfo(fd);
    if (info == -1) io_failure();
    if (!(info & DOS_DEVICE) || (info & DOS_NULL)) {
        /* Disk EOF is immediately readable, not an endless not-ready state.
         * getc also consumes libc read-ahead before consulting the handle. */
        ch = getc(fp);
        if (ch == EOF && ferror(fp)) io_failure();
        return ch;
    }
    fp->_flags |= _IOREADING;
    if ((info & DOS_CONSOLE) == DOS_CONSOLE)
        return console_byte(fp, fd, info);
    ready = ocm_dos_ready(fd);
    if (ready < 0) io_failure();
    if (!ready) return OCM_NOT_READY;
    ready = _sys_rawread(fd, (char *)&byte, 1);
    if (ready < 0) io_failure();
    if (!ready || (_sys_getmode(fd) == O_TEXT && byte == 26)) {
        fp->_flags |= _IOEOF;
        return EOF;
    }
    if (_sys_getmode(fd) == O_TEXT && byte == '\r') return OCM_NOT_READY;
    return byte;
}

static void set_mode(int fd, int info, long mode)
{
    int bits = mode == C_F_RAW ? info | DOS_RAW : info & ~DOS_RAW;
    if (ocm_dos_setinfo(fd, bits) < 0) io_failure();
    if (_setmode(fd, mode == C_F_RAW ? O_BINARY : O_TEXT) < 0)
        io_failure();
}

void ocm_file_mode(FILE *fp, long mode)
{
    int fd = fileno(fp), info, i, other;
    if ((fp->_flags & _IOWRITING) && fflush(fp) == EOF) io_failure();
    info = ocm_dos_getinfo(fd);
    if (info == -1) io_failure();
    if (!(info & DOS_DEVICE)) return; /* File contents retain their open mode. */
    set_mode(fd, info, mode);
    if ((info & DOS_CONSOLE) == DOS_CONSOLE) {
        /* output ! RAW applies to the console input too. Do not change any
         * standard handle that the DOS shell redirected to a file/device. */
        for (i = 0; i < 3; ++i) {
            if (i == fd) continue;
            other = ocm_dos_getinfo(i);
            if (other == -1) {
                if (errno == EBADF) continue;
                io_failure();
            }
            if ((other & (DOS_DEVICE | DOS_CONSOLE)) == (DOS_DEVICE | DOS_CONSOLE))
                set_mode(i, other, mode);
        }
        if (mode == C_F_RAW) text_eof = 0;
    }
}
