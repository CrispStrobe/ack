/** @file
 *  Program counter manipulation routines */

/* $Id$ */

#include "em_abs.h"
#include "global.h"
#include "alloc.h"
#include "trap.h"
#include "text.h"
#include "read.h"
#include "proctab.h"
#include "warn.h"

/* Extent of the fragment PC is in; set by newPC(). */
ptr tf_ep; /* first address of the active fragment */
ptr tf_ff; /* first address not in it */

void init_text(void)
{
	DB = i2p(NTEXT); /* set Descriptor Base */
	NProc = NPROC; /* set Number of Proc. Descriptors */
	PI = -1; /* initialize Procedure Identifier */
	PC = 0; /* initialize Program Counter */
	/* No fragment is active until newPC() admits a PC. */
	tf_ep = 0;
	tf_ff = 0;

	text = Malloc((size)p2i(DB), "text space");
}

/************************************************************************
 *	Program Counter division						*
 ************************************************************************
 *									*
 *	newPC(p)	- check and adjust PC.				*
 *									*
 ************************************************************************/

void newPC(ptr p)
{
	struct proc* pr;

	/* The table is indexed only for a procedure that exists.  PI is a signed
	 * guest value once an RSB has restored it, so the lower bound matters. */
	if (!pt_valid(PI))
	{
		wtrap(WARGP, EILLINS);
	}
	pr = &proctab[PI];

	if (p >= DB)
	{
		wtrap(WPCOVFL, EBADPC);
	}
	if (p < pr->pr_ep || p >= pr->pr_ff)
	{
		wtrap(WPCPROC, EBADPC);
	}
	PC = p;
	/* The operand fetch helpers are bounded by the active fragment; the
	 * only routine that gives PC a value is the one that records it. */
	tf_ep = pr->pr_ep;
	tf_ff = pr->pr_ff;
}

/* Refuse an operand span that is not inside the active fragment.
 *
 * tf_span_ok() has already failed.  Emit the trap the interpreter would take
 * when PC reaches the first byte after the operand, which is what a truncated
 * image produced before operands were checked: newPC() tests the text limit
 * before the fragment limit, so a span that also passes DB reports the text
 * limit.  EBADPC is not returnable, so the handler that ran before the old
 * trap is now simply not run.
 */
void tf_span_fault(ptr at, size n)
{
	ptr end = (at <= DB) ? at + n : DB;

	if (end >= DB)
	{
		wtrap(WPCOVFL, EBADPC);
	}
	else
	{
		wtrap(WPCPROC, EBADPC);
	}
}
