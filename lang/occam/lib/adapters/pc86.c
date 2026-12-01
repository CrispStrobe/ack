/* Bare PC console channels use real BIOS keyboard status/input services.
 * There are no disk file channels or advancing clock in this BSP. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"

extern int ocm_pc86_poll(void);
static int console_raw;

static void check_console(FILE *fp)
{
    int fd = fileno(fp);
    if (!_sys_validfd(fd)) {
        errno = EBADF;
        perror("Occam PC console");
        abort();
    }
}

int ocm_getc_nowait(FILE *fp)
{
    int ch;
    check_console(fp);
    ch = ocm_pc86_poll();
    if (ch == OCM_NOT_READY) return ch;
    if (!console_raw) {
        if (ch == '\r') ch = '\n';
        _sys_write_tty(ch);
    }
    return ch;
}

void ocm_putc(FILE *fp, int ch)
{
    check_console(fp);
    if (console_raw) _sys_rawwrite((unsigned char)ch);
    else if (putc(ch, fp) == EOF) {
        perror("Occam PC console");
        abort();
    }
}

void ocm_file_mode(FILE *fp, long mode)
{
    check_console(fp);
    if (fflush(stdout) == EOF || fflush(stderr) == EOF) {
        perror("Occam PC console");
        abort();
    }
    console_raw = mode == C_F_RAW;
}
