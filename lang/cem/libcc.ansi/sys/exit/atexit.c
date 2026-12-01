/* $Id$ */

#include <stdlib.h>
#include "atexits.h"

static void (*functab[NEXITS])(void);
static int funccnt;

static void callall(void)
{
	/* "Called in reversed order of their registration"; one registered
	 * while they run is called too. */
	while (funccnt)
		(*functab[--funccnt])();
}

int atexit(void (*func)(void))
{
	if (funccnt >= NEXITS)
		return 1;
	__exit_atexit = callall;
	functab[funccnt++] = func;
	return 0;
}
