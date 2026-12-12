/*
    Guest-to-host operand-stack addressing
*/

/* $Id$ */

#ifndef STACKMAP_H_
#define STACKMAP_H_

#include <stddef.h>

#include "global.h"

/*
 * The operand stack has ML+1 guest byte addresses, ML down to 0, held in a
 * host array whose first byte is guest address ML and whose last byte is
 * guest address 0.  Ranges are checked by subtraction before a host address
 * is formed, so a length near the end of the address range cannot wrap the
 * addition into a valid-looking low value.  Nothing forms "stack + ML" any
 * more: that pointer was one past the end of the allocation whenever the
 * stack had not grown to its limit, and writing the offset down as an index
 * means no pointer is computed until the address is known to be backed.
 *
 * The empty span (n == 0) is legal at the exclusive top ML+1, which is what
 * the pre-existing callers expect; it is not mapped.  Every mapped byte must
 * satisfy a <= ML, and every caller checks its span first.
 */
static inline int st_stack_span(ptr a, ptr n)
{
	if (a < SP)
	{
		return 0;
	}
	if (n == 0)
	{
		return a <= ML + 1;
	}
	if (n > ML + 1)
	{
		/* also rejects a negative length converted to ptr */
		return 0;
	}
	/* a <= ML and n-1 <= ML-a, written without forming a + n. */
	return a <= ML && n - 1 <= ML - a;
}

/** Host index of a validated guest stack byte. */
static inline size_t st_stack_index(ptr a)
{
	return (size_t)(ML - a);
}

/** Host address of a validated guest stack byte. */
static inline char* st_stack_byte(ptr a)
{
	return stack + st_stack_index(a);
}

#endif /* STACKMAP_H_ */
