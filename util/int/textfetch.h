/*
    Checked big-endian operand fetch from the program text
*/

/* $Id$ */

#ifndef TEXTFETCH_H_
#define TEXTFETCH_H_

#include <stddef.h>
#include <stdint.h>

#include "global.h"

/*
 * EM text is a byte sequence; every operand is stored big-endian (most
 * significant byte at the lowest address).  These helpers assemble an operand
 * from unsigned bytes and extend its sign explicitly from the operand's own
 * top bit.  They never shift a negative value, never rely on the signedness
 * of a plain char, and never convert an out-of-range value between signed
 * types, so the decoded value is the same on every host with CHAR_BIT == 8.
 *
 * An operand may not cross the end of the procedure fragment that PC is in.
 * It may *end* there: the last instruction of a fragment may finish exactly at
 * pr_ff, and the last fragment's may finish exactly at DB.  A fetch that would
 * pass either limit is refused before any byte is read, with the trap the
 * interpreter would otherwise take when PC reaches the first byte after the
 * operand (newPC() prefers the text limit to the fragment limit), so the
 * diagnostic and exit status of a truncated image do not change.
 *
 * tf_ep and tf_ff hold the extent of the active fragment.  They are set by
 * newPC(), the only routine that gives PC a new value, so a fetch needs no
 * procedure-table walk; before the first call they are both zero and every
 * operand is refused.
 *
 * The disassembler deliberately does not use these helpers: it walks all of
 * [0,DB) with its own unchecked reader, prints a bad opcode and continues
 * instead of trapping, and has no active procedure.  Decoder and debugger
 * access rules stay separate.
 */
extern ptr tf_ep; /* first address of the active fragment */
extern ptr tf_ff; /* first address not in it */

/** Does [at, at+n) lie inside the active fragment?  Pure; never traps. */
static inline int tf_span_ok(ptr at, size n)
{
	/* n > 0 first: the subtraction would wrap for a start above tf_ff. */
	return n > 0 && at >= tf_ep && at <= tf_ff && (ptr)n <= tf_ff - at;
}

/* Refuse [at, at+n) with the trap the next instruction fetch would take. */
void tf_span_fault(ptr at, size n);

/** Check one operand span; trap without reading if it is not backed. */
static inline void tf_check_span(ptr at, size n)
{
	if (!tf_span_ok(at, n))
	{
		tf_span_fault(at, n);
	}
}

/** The bytes at [at, at+n) as a big-endian unsigned value; n is 1, 2 or 4. */
static inline unsigned long tf_be_bits(ptr at, size n)
{
	unsigned long v = 0;

	switch (n)
	{
		case 1:
			v = (unsigned long)(unsigned char)text[p2i(at)];
			break;
		case 2:
			v = ((unsigned long)(unsigned char)text[p2i(at)] << 8)
			    | (unsigned long)(unsigned char)text[p2i(at + 1)];
			break;
		case 4:
			v = ((unsigned long)(unsigned char)text[p2i(at)] << 24)
			    | ((unsigned long)(unsigned char)text[p2i(at + 1)] << 16)
			    | ((unsigned long)(unsigned char)text[p2i(at + 2)] << 8)
			    | (unsigned long)(unsigned char)text[p2i(at + 3)];
			break;
		default: /* the dispatch table has no other operand width */
			break;
	}
	return v;
}

/** Sign-extend the low n*8 bits of "bits" to a long without signed overflow. */
static inline long tf_sign_extend(unsigned long bits, size n)
{
	int64_t v = (int64_t)((uint64_t)bits & ((UINT64_C(1) << (n * 8)) - 1));

	if ((uint64_t)v & (UINT64_C(1) << (n * 8 - 1)))
	{
		v -= (int64_t)(UINT64_C(1) << (n * 8));
	}
	return (long)v;
}

/** Fetch a signed n-byte operand at PC; PC advances past it. */
static inline long tf_arg_s(size n)
{
	long v;

	tf_check_span(PC, n);
	v = tf_sign_extend(tf_be_bits(PC, n), n);
	PC += n;
	return v;
}

/** Fetch an unsigned n-byte operand at PC; PC advances past it. */
static inline unsigned long tf_arg_u(size n)
{
	unsigned long v;

	tf_check_span(PC, n);
	v = tf_be_bits(PC, n);
	PC += n;
	return v;
}

/** Shortie operand: the opcode supplies the high byte, one byte follows. */
static inline long tf_shortie(int high)
{
	unsigned long low;

	tf_check_span(PC, 1);
	low = (unsigned long)(unsigned char)text[p2i(PC)];
	PC += 1;
	/* Multiplication, not a shift of a negative value; same EM value. */
	return (long)high * 256 + (long)low;
}

/** The escape byte of a secondary or tertiary opcode, checked. */
static inline unsigned int nextPCbyte_checked(void)
{
	unsigned int b;

	tf_check_span(PC, 1);
	b = (unsigned int)(unsigned char)text[p2i(PC)];
	PC += 1;
	return b;
}

#endif /* TEXTFETCH_H_ */
