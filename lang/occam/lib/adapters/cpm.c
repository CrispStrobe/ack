/* CP/M file channels use the actual BDOS console status and character calls.
 * Disk files retain the platform's 128-byte record and EOF semantics. */
#include <cpm.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include "cpmsys.h"
#include "ocm_chan.h"
#include "unixio.h"

static int console_raw;

static void io_failure(void)
{
    perror("Occam file channel");
    abort();
}

static int console_file(FILE *fp)
{
    int fd = fileno(fp);
    __init_file_descriptors();
    if (fd < 0 || fd >= NUM_FILE_DESCRIPTORS || !__fd[fd].fcb.f[0]) {
        errno = EBADF;
        io_failure();
    }
    return __fd[fd].fcb.dr == 0;
}

int ocm_getc_nowait(FILE *fp)
{
    int ch;
    if (console_file(fp)) {
        if (!cpm_const()) return OCM_NOT_READY;
        /* Poll separately so a ready NUL byte is not mistaken for no input. */
        return console_raw ? cpm_conio(0xff) : cpm_conin();
    }
    ch = getc(fp);
    if (ch == EOF && ferror(fp)) io_failure();
    return ch;
}

void ocm_putc(FILE *fp, int ch)
{
    if (console_raw && console_file(fp))
        cpm_conout((unsigned char)ch);
    else if (putc(ch, fp) == EOF)
        io_failure();
}

void ocm_file_mode(FILE *fp, long mode)
{
    if (!console_file(fp)) return;
    if (fflush(stdout) == EOF || fflush(stderr) == EOF) io_failure();
    console_raw = mode == C_F_RAW;
}
