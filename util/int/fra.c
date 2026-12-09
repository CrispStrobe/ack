/* $Id$ */

#include "em_abs.h"
#include "logging.h"
#include "global.h"
#include "mem.h"
#include "shadow.h"
#include "trap.h"
#include "fra.h"
#include "alloc.h"

#ifdef LOGGING
char* FRA_sh; /* shadowbytes */
#endif /* LOGGING */

void init_FRA(void)
{
	FRA = Malloc(FRALimit, "Function Return Area");
#ifdef LOGGING
	FRA_sh = Malloc(FRALimit, "shadowspace for Function Return Area");
#endif /* LOGGING */
	FRA_def = UNDEFINED; /* set FRA illegal */
}

void pushFRA(size sz)
{
	int i;

	if (sz == 0)
		return;

	/* The area holds FRALimit bytes; a wider result would read past its
	 * allocation.  The stack span itself is reserved and validated by
	 * st_inc() below, so only the source needs a bound here. */
	if (sz > FRALimit)
	{
		trap(EMEMFLT);
	}

	st_inc(max(sz, wsize));
	for (i = 0; i < sz; i++)
	{
		stack_loc(SP + i) = FRA[i];
#ifdef LOGGING
		st_sh(SP + i) = (i < FRASize ? FRA_sh[i] : UNDEFINED);
#endif /* LOGGING */
	}
}

void popFRA(size sz)
{
	int i;

	if (sz == 0)
		return;

	/* Both ends are bounded before the first byte moves: the area holds
	 * FRALimit bytes, and the result has to be backed by the operand stack.
	 * A trap here leaves the area and the stack unchanged. */
	if (sz > FRALimit || !is_in_stack(SP, sz))
	{
		trap(EMEMFLT);
	}

	for (i = 0; i < sz; i++)
	{
		FRA[i] = stack_loc(SP + i);
#ifdef LOGGING
		FRA_sh[i] = st_sh(SP + i);
#endif /* LOGGING */
	}
	st_dec(max(sz, wsize));
}
