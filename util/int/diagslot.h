/*
    Width-aware reads of pointer-sized slots for the diagnostic views.

    The dump routines used to decode a pointer slot with a two-or-four-byte
    macro (memdirect.h).  That is the same width assumption the execution path
    removed: it displays half of a wider slot and it trusts a caller-derived
    extent instead of the bytes the array actually holds.  Every diagnostic
    pointer display now goes through diag_pointer_bits(), which decodes exactly
    psize bytes, low byte first, after ptrslot_load() has validated the whole
    slot against the backing array's extent.  A refused slot leaves the caller
    free to fall back to its byte view; nothing is read past the backing bytes.
*/

#ifndef DIAGSLOT_H_
#define DIAGSLOT_H_

#include <stddef.h>
#include <stdint.h>

#include "global.h"
#include "mem.h"
#include "ptrslot.h"

/* The one pointer-slot reader behind the diagnostic displays.  "offset" is
 * the low-byte index in an array of "extent" bytes and successive guest bytes
 * advance by "stride" (+1 in data, -1 in the descending stack). */
static inline int diag_pointer_bits(const unsigned char* base, size_t extent, size_t offset,
    int stride, ptr* value)
{
	uint64_t bits = 0;

	/* A slot wider than the host's pointer type cannot be shown as a value
	 * (i2p would truncate it); the caller's byte view is the honest answer. */
	if ((size_t)psize > sizeof(ptr))
	{
		return 0;
	}
	if (!ptrslot_load(base, extent, offset, (size_t)psize, stride, &bits))
	{
		return 0;
	}
	*value = i2p(bits);
	return 1;
}

/* Operand stack: guest address "addr" is host index ML - addr, and the array
 * holds ML + 1 - SL bytes. */
static inline int diag_stack_pointer(ptr addr, ptr* value)
{
	if (!is_in_stack(addr, psize))
	{
		return 0;
	}
	return diag_pointer_bits(
	    (const unsigned char*)stack, (size_t)(ML + 1 - SL), st_stack_index(addr), -1, value);
}

/* Data area and heap: the guest address is the host index. */
static inline int diag_data_pointer(ptr addr, ptr* value)
{
	if (!is_in_data(addr, psize))
	{
		return 0;
	}
	return diag_pointer_bits((const unsigned char*)data, (size_t)p2i(HP), (size_t)p2i(addr), 1,
	    value);
}

/* Function Return Area: "limit" is the number of bytes the caller may show,
 * which is min(FRASize, FRALimit).  FRASize is assigned from a guest word, so
 * it is not on its own a statement about the area's allocation. */
static inline int diag_FRA_pointer(int addr, size limit, ptr* value)
{
	if (addr < 0 || (size)addr > limit - psize)
	{
		return 0;
	}
	return diag_pointer_bits(
	    (const unsigned char*)FRA, (size_t)FRALimit, (size_t)addr, 1, value);
}

#endif /* DIAGSLOT_H_ */
