/* $Id$ */
/* channel.c - basic channel handling routines */
#include <stdlib.h>
#include <unistd.h>
#include "ocm_chan.h"
#include "unixio.h"

#ifdef __i51
/* Interprocess channels and the scheduler cost a few KB that a program
 * with only console channels never uses. Every CHAN declaration calls
 * c_init (adapters/i51ipc.c), which installs ocm_ipc, and every PAR calls
 * pc_begin, which installs ocm_yield; both live in adapters/i51hook.c. */
#include "i51hook.h"
#endif

static void disaster(void)
{
#ifdef __i51
    write(2, "CHANNEL\n", 8);
    _exit(70);
#else
    static const char message[] = "Fatal error: Channel variable corrupted\n";
    write(2, message, sizeof(message) - 1);
    abort();
#endif
}

static ocm_file channel_file(chan *c)
{
    unsigned int index = (unsigned char)c->f.index;
    if (index >= OCM_FILE_COUNT || !(c->f.flgs & C_F_INUSE)) disaster();
#ifdef __i51
    return index;
#else
    return unix_file[index];
#endif
}

#ifdef __i51
static int ipc(int op, long *v, chan *c)
{
    if (!ocm_ipc) disaster();
    return ocm_ipc(op, v, c);
}
#else
void c_init(chan *c, unsigned z)
{
    while (z--) {
        c->type = C_T_CHAN;
        c++->c.synch = C_S_FREE;
    }
}
#endif

int chan_any(chan *c)
{
    switch (c->type) {
    case C_T_FILE: {
        int ch;
        ocm_file fp = channel_file(c);
        if ((c->f.flgs & C_F_READAHEAD) || ocm_eof(fp)) return 1;
        deadlock = 0; /* An external producer may still provide input. */
        ch = ocm_getc_nowait(fp);
        if (ch == OCM_NOT_READY) return 0;
        if (ch != EOF) {
            c->f.flgs |= C_F_READAHEAD;
            c->f.preread = ch;
        }
        return 1;
    }
    case C_T_CHAN:
#ifdef __i51
        return ipc(OCM_IPC_ANY, 0, c);
#else
        return c->c.synch == C_S_ANY;
#endif
    default:
        disaster();
    }
    return 0;
}

void chan_in(long *v, chan *c)
{
    switch (c->type) {
    case C_T_FILE:
#ifdef __i51
        while (!chan_any(c)) if (ocm_yield) ocm_yield();
#else
        while (!chan_any(c)) resumenext();
#endif
        if (c->f.flgs & C_F_READAHEAD) {
            *v = (unsigned char)c->f.preread;
            c->f.flgs &= ~C_F_READAHEAD;
        } else {
            *v = C_F_EOF;
        }
        break;
    case C_T_CHAN:
#ifdef __i51
        ipc(OCM_IPC_IN, v, c);
#else
        deadlock = 0;
        while (c->c.synch != C_S_ANY) resumenext();
        *v = c->c.val;
        c->c.synch = C_S_ACK;
#endif
        break;
    default:
        disaster();
    }
}

void chan_out(long v, chan *c)
{
    switch (c->type) {
    case C_T_FILE: {
        ocm_file fp = channel_file(c);
        if ((v & ~0xffL) == 0)
            ocm_putc(fp, (int)v);
        else if (v == C_F_TEXT || v == C_F_RAW)
            ocm_file_mode(fp, v);
        break;
    }
    case C_T_CHAN:
#ifdef __i51
        ipc(OCM_IPC_OUT, &v, c);
        break;
#else
        deadlock = 0;
        while (c->c.synch != C_S_FREE) resumenext();
        c->c.val = v;
        c->c.synch = C_S_ANY;
        deadlock = 0;
        while (c->c.synch != C_S_ACK) resumenext();
        c->c.synch = C_S_FREE;
        break;
#endif
    default:
        disaster();
    }
}
