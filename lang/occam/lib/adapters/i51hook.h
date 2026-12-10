/* i51 runtime hooks: a program links the interprocess channel code and the
 * scheduler only when it declares a channel or runs PAR. */
#ifndef OCM_I51HOOK_H
#define OCM_I51HOOK_H
#include "ocm_chan.h"

#define OCM_IPC_ANY 0
#define OCM_IPC_IN 1
#define OCM_IPC_OUT 2

/* Set by c_init: interprocess channel operation op on c, value at v. */
extern int (*ocm_ipc)(int op, long *v, chan *c);
/* Set by pc_begin: let the other processes run while console input waits. */
extern void (*ocm_yield)(void);
extern int deadlock;
#endif
