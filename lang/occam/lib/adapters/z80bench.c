/* Port 0 is an input latch, not a byte queue. Every input samples its current
 * value immediately; the board has no empty/EOF signal or terminal mode. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"

int ocm_getc_nowait(FILE *fp)
{
    if (fileno(fp) != 0 || !_sys_validfd(0)) {
        errno = EBADF;
        perror("Occam bench input");
        abort();
    }
    return _sys_rawread();
}

void ocm_file_mode(FILE *fp, long mode)
{
    fputs("Occam terminal modes are unavailable on z80bench\n", stderr);
    abort();
}
