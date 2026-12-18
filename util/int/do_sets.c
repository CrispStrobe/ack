/** @file
 *  Sources of the "SETS" group instructions
 */

/* $Id$ */

#include "em_abs.h"
#include "global.h"
#include "log.h"
#include "trap.h"
#include "mem.h"
#include "text.h"
#include "fra.h"
#include "switch.h"

static void bit_test(size), create_set(size);

/** INN w: Bit test on w byte set (bit number on top of stack) */
void DoINN(size l)
{
	LOG(("@Y6 DoINN(%ld)", l));
	spoilFRA();
	bit_test(arg_w(l));
}

/** SET w: Create singleton w byte set with bit n on (n is top of stack) */
void DoSET(size l)
{
	LOG(("@Y6 DoSET(%ld)", l));
	spoilFRA();
	create_set(arg_w(l));
}

/** Bit testing. Tests whether the bit with number to be found
 *  on TOS is on in 'w'-byte set.
 *  ON --> push 1 on stack.
 *  OFF -> push 0 on stack.
 **/
static void bit_test(size w)
{
	int bitno = (int)swpop(); /* bitno on TOS */
	char test_byte = (char)0; /* default value to be tested */
	int wordoff = bitno / 8;
	int bitoff = bitno % 8;
	int valid;

	if (bitoff < 0)
		bitoff += 8;
	/* Negative numbers and bits beyond the w-byte set are invalid. */
	valid = (bitno >= 0) && (wordoff >= 0) && ((size)wordoff < w);

	if (must_test && !(IgnMask & BIT(ESET)))
	{
		/* Only w*8 bits CAN be tested */
		if (!valid)
		{
			trap(ESET);
		}
	}
	/* An ignored trap must not turn into an out-of-bounds stack read. */
	if (valid)
		test_byte = stack_loc(SP + wordoff);
	st_dec(w);
	wpush((long)((valid && (test_byte & BIT(bitoff))) ? 1 : 0));
}

/** Set creation. Creates a singleton 'w'-byte set with as
 *  singleton member, the bit with number on TOS.
 *  The w bytes constituting the set are
 *  pushed on the stack.
 **/
static void create_set(size w)
{
	int bitno = (int)swpop();
	size nbytes = w;
	int wordoff = bitno / 8;
	int bitoff = bitno % 8;
	int valid;

	if (bitoff < 0)
		bitoff += 8;
	/* Negative numbers and bits beyond the w-byte set are invalid. */
	valid = (bitno >= 0) && (wordoff >= 0) && ((size)wordoff < w);

	st_inc(nbytes);
	while (--nbytes >= 0)
	{
		st_stn(SP + nbytes, 0L, 1L);
	}

	if (must_test && !(IgnMask & BIT(ESET)))
	{
		if (!valid)
		{
			trap(ESET);
		}
	}
	/* An ignored trap must not turn into an out-of-bounds stack write. */
	if (valid)
		st_stn(SP + wordoff, (long)BIT(bitoff), 1L);
}
