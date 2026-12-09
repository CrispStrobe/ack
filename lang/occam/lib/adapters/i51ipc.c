/* Interprocess channels, linked by the c_init of a CHAN declaration. */
#include "ocm_proc.h"
#include "i51hook.h"

static int ipc_op(int op, long *v, chan *c)
{
    switch (op) {
    case OCM_IPC_ANY:
        return c->c.synch == C_S_ANY;
    case OCM_IPC_IN:
        deadlock = 0;
        while (c->c.synch != C_S_ANY) resumenext();
        *v = c->c.val;
        c->c.synch = C_S_ACK;
        break;
    default:
        deadlock = 0;
        while (c->c.synch != C_S_FREE) resumenext();
        c->c.val = *v;
        c->c.synch = C_S_ANY;
        deadlock = 0;
        while (c->c.synch != C_S_ACK) resumenext();
        c->c.synch = C_S_FREE;
    }
    return 0;
}

void c_init(chan *c, unsigned z)
{
    ocm_ipc = ipc_op;
    while (z--) {
        c->type = C_T_CHAN;
        c++->c.synch = C_S_FREE;
    }
}
