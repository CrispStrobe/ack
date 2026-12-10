/* Real UART1 byte readiness on all maintained 8051 targets. */
#include <unistd.h>
#include "ocm_chan.h"
#include "unixio.h"
#include <stddef.h>

/* adapters/i51init.e lays out the console channels byte by byte. */
typedef char channel_layout_check[
    sizeof(chan) == sizeof(int) + sizeof(long) ? 1 : -1];
typedef char channel_value_offset_check[
    offsetof(chan, c.val) == sizeof(int) ? 1 : -1];
typedef char file_layout_check[
    offsetof(chan, f.index) == 1 && offsetof(chan, f.flgs) == 2 ? 1 : -1];

#define SCON (*(volatile unsigned char *)0xff98)
#define SBUF (*(volatile unsigned char *)0xff99)

static unsigned char raw;

int ocm_getc_nowait(ocm_file fd)
{
    unsigned char ch;
    (void)fd;
    if (!(SCON & 1)) return OCM_NOT_READY;
    ch = SBUF;
    SCON &= (unsigned char)~1;
    if (!raw && ch == '\r') ch = '\n';
    return ch;
}

void ocm_putc(ocm_file fd, int ch)
{
    unsigned char byte = ch;
    if (!raw && byte == '\n') write(fd, "\r", 1);
    write(fd, &byte, 1);
}

void ocm_file_mode(ocm_file fd, long mode)
{
    (void)fd;
    /* No buffering or terminal driver exists: the adapter owns CR/LF mode. */
    raw = mode == C_F_RAW;
}
