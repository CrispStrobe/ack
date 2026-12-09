/* Shared scheduler state, apart from the code that uses it (i51hook.h). */
#include "i51hook.h"

int deadlock;
int (*ocm_ipc)(int op, long *v, chan *c);
void (*ocm_yield)(void);
