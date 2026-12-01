/*
 * (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 * Callback registration split from halt.c so programs with no epilogues do
 * not link the 32-entry table. Capacity and reverse registration order remain
 * the same, including callbacks registered while cleanup is running.
 */
#include "libm2.h"

#define MAXPROCS 32
static int callindex = 0;
static void (*proclist[MAXPROCS])(void);
extern void (*_m2_epilogue)(void);

static void call_registered(void)
{
	while (--callindex >= 0)
		(*proclist[callindex])();
	callindex = 0;
}

int CallAtEnd(void (*p)(void))
{
	if (callindex >= MAXPROCS)
		return 0;
	proclist[callindex++] = p;
	_m2_epilogue = call_registered;
	return 1;
}
