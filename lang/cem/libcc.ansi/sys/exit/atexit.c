/* $Id$ */

#include <stdlib.h>
#include "atexits.h"

void (*__functab[NEXITS])(void);
int __funccnt = 0;

static void call_registered(void)
{
	/* "Called in reversed order of their registration". A callback can
	 * register another callback; inspect the current count each time. */
	while (__funccnt)
		(*__functab[--__funccnt])();
}

int atexit(void (*func)(void))
{
	if (__funccnt >= NEXITS)
		return 1;
	__functab[__funccnt++] = func;
	__exit_callbacks = call_registered;
	return 0;
}
