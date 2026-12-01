#include "ocm_chan.h"
#include "unixio.h"
#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

static int take(void)
{
    unsigned int left = 65535;
    int ch;
    do {
        ch = ocm_getc_nowait(0);
        if (ch != OCM_NOT_READY) return ch;
    } while (--left);
    return -99;
}

int main(void)
{
    int first, second, raw_cr, text_lf;
    ocm_file_mode(1, C_F_RAW);
    first = take();
    if (first != WRONG_EXPECTATION) return 91;
    second = take();
    if (second != 255) return 92;
    raw_cr = take();
    if (raw_cr != '\r') return 93;
    ocm_file_mode(1, C_F_TEXT);
    text_lf = take();
    if (text_lf != '\n') return 94;
    if (ocm_getc_nowait(0) != OCM_NOT_READY) return 95;
    /* Finish RX before TX: the pinned emulator shares SBUF storage, unlike
     * the hardware's separate receive and transmit buffers. */
    ocm_file_mode(1, C_F_RAW);
    ocm_putc(1, first);
    ocm_putc(1, second);
    ocm_putc(1, raw_cr);
    ocm_putc(1, '\n');
    ocm_file_mode(1, C_F_TEXT);
    ocm_putc(1, 'T');
    ocm_putc(1, text_lf);
    return 0;
}
