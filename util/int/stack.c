/** \file
    Stack manipulation routines.
*/

/* $Id$ */

#include <stdio.h>
#include <string.h>

#include "em_abs.h"
#include "logging.h"
#include "nofloat.h"
#include "global.h"
#include "log.h"
#include "warn.h"
#include "trap.h"
#include "alloc.h"
#include "memdirect.h"
#include "mem.h"
#include "ptrslot.h"
#include "shadow.h"
#include "stack.h"
#include "data.h"
#include "rsb.h"
#include "int_io.h"
#include "wide.h"

/** initial stack size in bytes */
#define STACKSIZE 1000L

extern size maxstack; /* from main.c */

#ifdef LOGGING
char* stack_sh; /* shadowbytes */
static void st_clear_area(ptr, ptr);
#endif /* LOGGING */

static void warn_stbits(ptr, size);

/** Initialize and allocate the operand stack space "stack". */
void init_stack(void)
{
	ML = max_addr; /* set Memory Limit */
	SP = ML + 1; /* initialize Stack Pointer */
	SL = ML + 1; /* initialize Stack Limit */
	LB = ML + 1; /* initialize Local Base */
	AB = ML + 1; /* initialize Actual Base */

	SL = ML + 1 - STACKSIZE; /* initialize Stack Limit */
	stack = Malloc(STACKSIZE, "stack space");
#ifdef LOGGING
	stack_sh = Malloc(STACKSIZE, "shadowspace for stack");
	st_clear_area(ML, SL);
#endif /* LOGGING */
}

/************************************************************************
 *	EM-register division.						*
 ************************************************************************
 *									*
 *	newSP(p)	- check and adjust StackPointer.		*
 *	incSP(n)	- increment stack pointer. n already checked	*
 *	decSP(n)	- decrement stack pointer. n already checked	*
 *	newLB(p)	- check and adjust Local Base and Actual Base	*
 *									*
 ************************************************************************/

/** Set the value of the stack pointer "SP" to the value "ap".
 *  Full validation of the new value is done beforehand.
 */
void newSP(ptr ap)
{
	ptr p = ap;

	LOG(("@s6 newSP(%lu), ML = %lu, SP = %lu", p, ML, SP));
	if (LB < p)
	{
		wtrap(WSPGTLB, ESTACK);
	}
	if (!is_wordaligned(p))
	{
		wtrap(WSPODD, ESTACK);
	}
	if (p < SP)
	{
		if (wide_shared_active)
		{
			/* The restricted high guest window never grows its host backing. */
			if (p < SL)
				fatal("EM44W shared: stack budget exhausted");
			memset(stack + st_stack_index(SP - 1), 0, (size_t)(SP - p));
		}
		if (p < HP)
		{
			wtrap(WSPINHEAP, ESTACK);
		}
		if (maxstack > 0)
		{
			/* more than allowed on command line */
			if (ML - p > (ptr)maxstack)
			{
				warning(WESTACK);
				trap(ESTACK);
			}
		}
		if (p < SL)
		{
			/* extend stack space */
			size stacksize = ML + 1 - p;

			stacksize = allocfrac(stacksize);
			SL = ML + 1 - stacksize;
			stack = Realloc(stack, (size)(stacksize), "stack space");
#ifdef LOGGING
			stack_sh = Realloc(stack_sh, (size)(stacksize), "shadowspace for stack");
#endif /* LOGGING */
		}

#ifdef LOGGING
		st_clear_area(SP - 1, p);
#endif /* LOGGING */
	}
	SP = p;
}

/** Increment stack pointer "SP" by "n" bytes.
 * Full validation on stack alignment and address is done.
 */
void incSP(size n)
{
	ptr p = SP - n;

	if (p < HP || maxstack || p < SL || wide_shared_active)
		newSP(p);
	else
	{
		LOG(("@s6 newSP(%lu), ML = %lu, SP = %lu", p, ML, SP));
#ifdef LOGGING
		/* inline version of st_clear_area.
		 */
		SP = p;
		{
			while (n--)
			{
				st_undef(p);
				p++;
			}
		}
#endif
	}
}

/** Decrement stack pointer "SP" by "n" bytes.
 *  Full validation on stack alignment and address is done.
 */
void decSP(size n)
{
	ptr p = SP + n;

	if (LB < p)
		newSP(p);
	else
	{
		LOG(("@s6 newSP(%lu), ML = %lu, SP = %lu", p, ML, SP));
		SP = p;
	}
}

void newLB(ptr p)
{
	if (!in_stack(p))
	{
		wtrap(WLBOUT, ESTACK);
	}
	if (!is_wordaligned(p))
	{
		wtrap(WLBODD, ESTACK);
	}
	if (!is_LB(p))
	{
		wtrap(WLBRSB, ESTACK);
	}
	/* The whole Return Status Block has to be backed, not just its first
	 * byte: argument and local bases are derived from LB + rsbsize, so a
	 * base whose block runs past the top has no argument base at all. */
	if (!is_in_stack(p, rsbsize))
	{
		wtrap(WLBOUT, ESTACK);
	}
	LB = p;
	AB = LB + rsbsize;
}

/************************************************************************
 *	Stack store division.						*
 ************************************************************************
 *									*
 *	st_stdp(addr, p)	- STore Data Pointer.			*
 *	st_stip(addr, p)	- STore Instruction Pointer.		*
 *	st_stn(addr, l, n)	- STore N byte integer.			*
 *	st_stw(addr, l)		- STore wordsize integer.		*
 *	st_stf(addr, f, n)	- STore Floating point number.		*
 *									*
 ************************************************************************/

static void st_store_pointer(ptr addr, ptr ap, int instruction)
{
	unsigned char bytes[8];

	ch_in_stack(addr, psize);
	ch_wordaligned(addr);
	/* Narrow stores keep only the low psize bytes. Stage them so each
	 * protection check still precedes its byte write and tag update. */
	if (!ptrslot_store(bytes, sizeof bytes, 0, psize, 1, ap))
		trap(EMEMFLT);
	for (size i = 0; i < psize; i++, addr++)
	{
		ch_st_prot(addr);
		((unsigned char*)stack)[st_stack_index(addr)] = bytes[i];
		if (instruction)
		{
			st_ip(addr);
		}
		else
		{
			st_dp(addr);
		}
	}
}

/** Store data pointer "ap" at address "addr". */
void st_stdp(ptr addr, ptr ap)
{
	LOG(("@s6 st_stdp(%lu, %lu)", addr, ap));
	st_store_pointer(addr, ap, 0);
}

/** Store code pointer "ap" at address "addr". */
void st_stip(ptr addr, ptr ap)
{
	LOG(("@s6 st_stip(%lu, %lu)", addr, ap));
	st_store_pointer(addr, ap, 1);
}

/** Store an integer value "al" of "n" bytes in size in stack at address "addr".
 *  Full validation is done on "addr" before storing into it.
 */
void st_stn(ptr addr, long al, size n)
{
	int i;
	long l = al;
#ifdef LOGGING
	/* a psize zero is ambiguous */
	int sh_flags = (l == 0 && n == psize) ? (SH_INT | SH_DATAP) : SH_INT;
#endif

	LOG(("@s6 st_stn(%lu, %ld, %lu)", addr, l, n));
	ch_in_stack(addr, n);
	ch_aligned(addr, n);

	/* store the bytes */
	for (i = (int)n; i > 0; i--, addr++)
	{
		ch_st_prot(addr);
		stack_loc(addr) = (char)l;
#ifdef LOGGING
		st_sh(addr) = sh_flags;
#endif /* LOGGING */
		l = l >> 8;
	}
}

/** Store an integer value "al" of word size bytes in stack at address "addr".
 *  Full validation is done on "addr" before storing into it.
 */
void st_stw(ptr addr, long al)
{
	int i;
	long l = al;
#ifdef LOGGING
	/* a psize zero is ambiguous */
	int sh_flags = (l == 0 && wsize == psize) ? (SH_INT | SH_DATAP) : SH_INT;
#endif

	LOG(("@s6 st_stw(%lu, %ld)", addr, l));
	ch_w_in_stack(addr);
	ch_wordaligned(addr);

	/* store the bytes */
	for (i = (int)wsize; i > 0; i--, addr++)
	{
		ch_st_prot(addr);
		stack_loc(addr) = (char)l;
#ifdef LOGGING
		st_sh(addr) = sh_flags;
#endif /* LOGGING */
		l = l >> 8;
	}
}

#ifndef NOFLOAT
/** Store a real value "f" of "n" bytes in size in stack at address "addr".
 *  Full validation is done on "addr" before storing into it.
 */
void st_stf(ptr addr, double f, size n)
{
	char* cp = (char*)&f;
	float fl;
	int i;

	LOG(("@s6 st_stf(%lu, %g, %lu)", addr, f, n));
	ch_in_stack(addr, n);
	ch_wordaligned(addr);
	if ((int)n == 4)
	{
		fl = f;
		cp = (char*)&fl;
	}
	for (i = (int)n; i > 0; i--, addr++)
	{
		ch_st_prot(addr);
		stack_loc(addr) = *(cp++);
		st_fl(addr);
	}
}
#endif /* NOFLOAT */

/************************************************************************
 *	Stack load division.						*
 ************************************************************************
 *									*
 *	st_lddp(addr)	- LoaD Data Pointer from stack.			*
 *	st_ldip(addr)	- LoaD Instruction Pointer from stack.		*
 *	st_ldu(addr, n)	- LoaD n Unsigned bytes from stack.		*
 *	st_lduw(addr)	- LoaD wsize Unsigned bytes from stack.		*
 *	st_lds(addr, n)	- LoaD n Signed bytes from stack.		*
 *	st_ldsw(addr)	- LoaD wsize Signed bytes from stack.		*
 *	st_ldf(addr, n)	- LoaD Floating point number from stack.	*
 *									*
 ************************************************************************/

/* Call only after the guest span and its shadow have been checked. */
static ptr st_load_pointer_bits(ptr addr)
{
	uint64_t bits = 0;
	if (!ptrslot_load((const unsigned char*)stack, ML + 1 - SL,
	                  st_stack_index(addr), psize, -1, &bits))
		trap(EMEMFLT);
	return i2p(bits);
}

/** Loads and returns a data pointer stored on the stack
 * at address "addr".
 */
ptr st_lddp(ptr addr)
{
	ptr p;

	LOG(("@s6 st_lddp(%lu)", addr));

	ch_in_stack(addr, psize);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_st_set(addr, psize, SH_DATAP))
	{
		warning(WLDPEXP);
		warn_stbits(addr, psize);
	}
#endif /* LOGGING */

	p = st_load_pointer_bits(addr);
	LOG(("@s6 st_lddp() returns %lu", p));
	return (p);
}

/** Loads and returns a core pointer stored on the stack
 * at address "addr".
 */
ptr st_ldip(ptr addr)
{
	ptr p;

	LOG(("@s6 st_ldip(%lu)", addr));

	ch_in_stack(addr, psize);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_st_set(addr, psize, SH_INSP))
	{
		warning(WLIPEXP);
		warn_stbits(addr, psize);
	}
#endif /* LOGGING */

	p = st_load_pointer_bits(addr);
	LOG(("@s6 st_ldip() returns %lu", p));
	return (p);
}

/** Loads and returns an unsigned integer value of
 * "n" bytes in size stored in the stack at address
 * "addr".
 */
unsigned long st_ldu(ptr addr, size n)
{
	int i;
	unsigned long u = 0;

	LOG(("@s6 st_ldu(%lu, %lu)", addr, n));

	ch_in_stack(addr, n);
	ch_aligned(addr, n);
#ifdef LOGGING
	if (!is_st_set(addr, n, SH_INT))
	{
		warning(n == 1 ? WLCEXP : WLIEXP);
		warn_stbits(addr, n);
	}
#endif /* LOGGING */

	addr += n - 1;
	for (i = (int)n - 1; i >= 0; i--, addr--)
	{
		u = (u << 8) | (btou(stack_loc(addr)));
	}
	LOG(("@s6 st_ldu() returns %ld", u));
	return (u);
}

/** Loads and returns an unsigned integer value of
 * word size bytes stored in the stack at address
 * "addr".
 */
unsigned long st_lduw(ptr addr)
{
	int i;
	unsigned long u = 0;

	LOG(("@s6 st_lduw(%lu)", addr));

	ch_w_in_stack(addr);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_st_set(addr, wsize, SH_INT))
	{
		warning(WLIEXP);
		warn_stbits(addr, wsize);
	}
#endif /* LOGGING */

	addr += wsize - 1;
	for (i = (int)wsize - 1; i >= 0; i--, addr--)
	{
		u = (u << 8) | (btou(stack_loc(addr)));
	}
	LOG(("@s6 st_lduw() returns %ld", u));
	return (u);
}

/** Loads and returns a signed integer value of
 * "n" bytes in size stored in the stack at address
 * "addr".
 */
long st_lds(ptr addr, size n)
{
	int i;
	long l;

	LOG(("@s6 st_lds(%lu, %lu)", addr, n));

	ch_in_stack(addr, n);
	ch_aligned(addr, n);
#ifdef LOGGING
	if (!is_st_set(addr, n, SH_INT))
	{
		warning(n == 1 ? WLCEXP : WLIEXP);
		warn_stbits(addr, n);
	}
#endif /* LOGGING */

	addr += n - 2;
	l = btos(stack_loc(addr + 1));
	for (i = n - 2; i >= 0; i--, addr--)
	{
		/* Accumulate the sign-extended prefix without shifting a negative long. */
		l = l * 256 + btou(stack_loc(addr));
	}
	LOG(("@s6 st_lds() returns %ld", l));
	return (l);
}

/** Loads and returns a signed integer value of
 * word size bytes stored in the stack at address
 * "addr".
 */
long st_ldsw(ptr addr)
{
	int i;
	long l;

	LOG(("@s6 st_ldsw(%lu)", addr));

	ch_w_in_stack(addr);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_st_set(addr, wsize, SH_INT))
	{
		warning(WLIEXP);
		warn_stbits(addr, wsize);
	}
#endif /* LOGGING */

	addr += wsize - 2;
	l = btos(stack_loc(addr + 1));
	for (i = wsize - 2; i >= 0; i--, addr--)
	{
		/* As in st_lds, keep the sign-extended prefix in range. */
		l = l * 256 + btol(stack_loc(addr));
	}
	LOG(("@s6 st_ldsw() returns %ld", l));
	return (l);
}

#ifndef NOFLOAT
/** Loads and returns a real value of "n" bytes
 * stored in the stack at address "addr".
 */
double st_ldf(ptr addr, size n)
{
	double f = 0.0;
	float fl = 0.0f;
	char* cp;
	int i;

	LOG(("@s6 st_ldf(%lu, %lu)", addr, n));

	if ((int)n == 4)
	{
		cp = (char*)&fl;
	}
	else
	{
		cp = (char*)&f;
	}
	ch_in_stack(addr, n);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_st_set(addr, n, SH_FLOAT))
	{
		warning(WLFEXP);
		warn_stbits(addr, n);
	}
#endif /* LOGGING */

	for (i = (int)n; i > 0; i--, addr++)
	{
		*(cp++) = stack_loc(addr);
	}
	if ((int)n == 4)
	{
		f = fl;
	}
	return (f);
}
#endif /* NOFLOAT */

/************************************************************************
 *	Stack move division						*
 ************************************************************************
 *									*
 *	st_mvs(s2, s1, n) - Move n bytes in stack from s1 to s2.	*
 *	st_mvd(s, d, n) - Move n bytes from d in data to s in stack.	*
 *									*
 *	st_mvs(): The intention is to copy the contents of addresses	*
 *	s1, s1+1....s1-(n-1) to addresses s2, s2+1....s2+(n-1).		*
 *	All addresses are expected to be in the stack. This condition	*
 *	is checked for. The shadow bytes of the bytes to be filled in,	*
 *	are marked identical to the source-shadow bytes.		*
 *									*
 *	st_mvd(), dt_mvd() and dt_mvs() act identically (see data.c).	*
 *									*
 ************************************************************************/

/** Moves "n" bytes from stack address "s1" to
 * stack address "s2".
 */
void st_mvs(ptr s2, ptr s1, size n)
/* s1 -> s2 */
{
	int i;

	ch_in_stack(s1, n);
	ch_wordaligned(s1);
	ch_in_stack(s2, n);
	ch_wordaligned(s2);

	for (i = (int)n; i > 0; i--, s1++, s2++)
	{
		ch_st_prot(s2);
		ch_st_prot(s1);
		stack_loc(s2) = stack_loc(s1);
#ifdef LOGGING
		st_sh(s2) = st_sh(s1) & ~SH_PROT;
#endif /* LOGGING */
	}
}

/** Move "n" bytes from data pointer "d" to
 * stack address "s".
 */
void st_mvd(ptr s, ptr d, size n)
/* d -> s */
{
	int i;

	ch_in_data(d, n);
	ch_wordaligned(d);
	ch_in_stack(s, n);
	ch_wordaligned(s);

	for (i = (int)n; i > 0; i--, s++, d++)
	{
		ch_st_prot(s);
		stack_loc(s) = data_loc(d);
#ifdef LOGGING
		st_sh(s) = dt_sh(d) & ~SH_PROT;
#endif /* LOGGING */
	}
}

/************************************************************************
 *	Stack pop division.						*
 ************************************************************************
 *									*
 *	dppop()		- pop a data ptr, return a ptr.			*
 *	upop(n)		- pop n unsigned bytes, return a long.		*
 *	uwpop()		- pop wsize unsigned bytes, return a long.	*
 *	spop(n)		- pop n signed bytes, return a long.		*
 *	swpop()		- pop wsize signed bytes, return a long.	*
 *	pop_dt(d, n)	- pop n bytes, store at address d in data.	*
 *	popw_dt(d)	- pop wsize bytes, store at address d in data.	*
 *	pop_st(s, n)	- pop n bytes, store at address s in stack.	*
 *	popw_st(s)	- pop wsize bytes, store at address s in stack.	*
 *	fpop()		- pop a floating point number.			*
 *	wpop()		- pop a signed word, don't care about any type.	*
 *									*
 ************************************************************************/

/** Pop and return as a data pointer from the stack. */
ptr dppop(void)
{
	ptr p;

	p = st_lddp(SP);
	decSP(psize);
	LOG(("@s7 dppop(), return: %lu", p));
	return (p);
}

/** Pop and return as an unsigned integer "n" bytes from the stack. */
unsigned long upop(size n)
{
	unsigned long l;

	l = st_ldu(SP, n);
	decSP(max(n, wsize));
	LOG(("@s7 upop(), return: %lu", l));
	return (l);
}

/** Pop an eight-byte integer without depending on the host's long width.
 *  Existing word/pointer operations keep their narrower stack interfaces.
 */
uint64_t upop64(void)
{
	uint64_t value = 0;
	int i;

	ch_in_stack(SP, 8L);
	ch_wordaligned(SP);
#ifdef LOGGING
	if (!is_st_set(SP, 8L, SH_INT))
	{
		warning(WLIEXP);
		warn_stbits(SP, 8L);
	}
#endif
	for (i = 7; i >= 0; i--)
		value = (value << 8) | btou(stack_loc(SP + i));
	decSP(8L);
	LOG(("@s7 upop64(), return: %llu", (unsigned long long)value));
	return value;
}

/** Pop and return a word size unsigned integer from the stack. */
unsigned long uwpop(void)
{
	unsigned long l;

	l = st_lduw(SP);
	decSP(wsize);
	LOG(("@s7 uwpop(), return: %lu", l));
	return (l);
}

/** Pop and return as an integer "n" bytes from the stack. */
long spop(size n)
{
	long l;

	l = st_lds(SP, n);
	decSP(max(n, wsize));
	LOG(("@s7 spop(), return: %ld", l));
	return (l);
}

/** Pop and return a word size signed integer from the stack. */
long swpop(void)
{
	long l;

	l = st_ldsw(SP);
	decSP(wsize);
	LOG(("@s7 swpop(), return: %ld", l));
	return (l);
}

/** Pop "n" bytes from the stack and store them at data pointer
 *  address "d".
 */
void pop_dt(ptr d, size n)
{
	if (n < wsize)
		dt_stn(d, (long)upop(n), n);
	else
	{
		dt_mvs(d, SP, n);
		decSP(n);
	}
}

/** Pop word size bytes from the stack and store them at data pointer
 *  address "d".
 */
void popw_dt(ptr d)
{
	dt_mvs(d, SP, wsize);
	decSP(wsize);
}

/** Pop "n" bytes from the stack and store them at stack address "s". */
void pop_st(ptr s, size n)
{
	if (n < wsize)
		st_stn(s, (long)upop(n), n);
	else
	{
		st_mvs(s, SP, n);
		decSP(n);
	}
}

/** Pop word size bytes from the stack and store them at stack
 *  address "s".
 */
void popw_st(ptr s)
{
	st_mvs(s, SP, wsize);
	decSP(wsize);
}

#ifndef NOFLOAT
/** Pop a real value of "n" bytes from the stack. */
double fpop(size n)
{
	double d;

	d = st_ldf(SP, n);
	decSP(n);
	return (d);
}

/** Pop the IEEE representation of a validated four- or eight-byte float.
 * Use the native object byte order, as st_ldf does, without evaluating the
 * floating value. This preserves signalling NaNs until the conversion
 * applies its explicit policy. Keep floating shadow diagnostics intact.
 */
uint64_t fpop_bits(size n)
{
	uint64_t value = 0;
	uint32_t narrow = 0;
	char* bytes = n == 4 ? (char*)&narrow : (char*)&value;
	int i;

	ch_in_stack(SP, n);
	ch_wordaligned(SP);
#ifdef LOGGING
	if (!is_st_set(SP, n, SH_FLOAT))
	{
		warning(WLFEXP);
		warn_stbits(SP, n);
	}
#endif /* LOGGING */
	for (i = 0; i < (int)n; i++)
		bytes[i] = stack_loc(SP + i);
	decSP(n);
	return n == 4 ? narrow : value;
}
#endif /* NOFLOAT */

/** Pop a word size value, independently of its type. */
long wpop(void)
{
	long l;

	l = w_in_stack(SP);
	decSP(wsize);
	return (l);
}

/************************************************************************
 *	Stack push division.						*
 ************************************************************************
 *									*
 *	dppush(p)	- push a data ptr, load from p.			*
 *	wpush(l)	- push a word, load from l.			*
 *	npush(l, n)	- push n bytes, load from l.			*
 *	push_dt(d, n)	- push n bytes, load from address d in data.	*
 *	pushw_dt(d)	- push wsize bytes, load from address d in data.*
 *	push_st(s, n)	- push n bytes, load from address s in stack.	*
 *	pushw_st(s)	- push wsize bytes, load from address s in stack.*
 *	fpush(f, n)	- push a floating point number, of size n.	*
 *									*
 ************************************************************************/

/** Push a data pointer "p" unto the stack. */
void dppush(ptr p)
{
	incSP(psize);
	st_stdp(SP, p);
}

/** Push a word size integer "l" unto the stack. */
void wpush(long l)
{
	incSP(wsize);
	st_stw(SP, l);
}

/** Push "n" bytes from value "l" unto the stack. */
void npush(long l, size n)
{
	if (n <= wsize)
	{
		incSP(wsize);
		if (n == 1)
			l &= MASK1;
		else if (n == 2)
			l &= MASK2;
		st_stw(SP, l);
	}
	else
	{
		incSP(n);
		st_stn(SP, l, n);
	}
}

/** Push an eight-byte integer without narrowing through the host's long.
 *  The byte order and shadow type match the existing integer stack format;
 *  the EM word and pointer sizes remain unchanged.
 */
void upush64(uint64_t value)
{
	int i;

	LOG(("@s7 upush64(%llu)", (unsigned long long)value));
	incSP(8L);
	ch_in_stack(SP, 8L);
	ch_wordaligned(SP);
	for (i = 0; i < 8; i++)
	{
		ch_st_prot(SP + i);
		stack_loc(SP + i) = (char)(value & UINT64_C(255));
#ifdef LOGGING
		st_sh(SP + i) = SH_INT;
#endif /* LOGGING */
		value >>= 8;
	}
}

/** Push "n" bytes of data pointed to by the
 *  data pointer "d" unto the stack.
 */
void push_dt(ptr d, size n)
{
	if (n < wsize)
	{
		npush((long)dt_ldu(d, n), n);
	}
	else
	{
		incSP(n);
		st_mvd(SP, d, n);
	}
}

/** Push word size bytes of data pointed to by
 * the data pointer "d" unto the stack.
 */
void pushw_dt(ptr d)
{
	incSP(wsize);
	st_mvd(SP, d, wsize);
}

/** Push "n" bytes of data pointed to by the
 * stack pointer "s" unto the stack.
 */
void push_st(ptr s, size n)
{
	if (n < wsize)
	{
		npush((long)st_ldu(s, n), n);
	}
	else
	{
		incSP(n);
		st_mvs(SP, s, n);
	}
}

/** Push word size bytes of data pointed to by
 * the stack pointer "s" unto the stack.
 */
void pushw_st(ptr s)
{
	incSP(wsize);
	st_mvs(SP, s, wsize);
}

#ifndef NOFLOAT
/** Push a real value of "n" bytes unto the stack. */
void fpush(double f, size n)
{
	incSP(n);
	st_stf(SP, f, n);
}

/** Push IEEE bits in the same native object byte order as st_stf, marking
 * them as floating data without a host floating conversion. The caller
 * has validated n as four or eight bytes. */
void fpush_bits(uint64_t value, size n)
{
	uint32_t narrow = (uint32_t)value;
	const char* bytes = n == 4 ? (const char*)&narrow : (const char*)&value;
	int i;

	incSP(n);
	ch_in_stack(SP, n);
	ch_wordaligned(SP);
	for (i = 0; i < (int)n; i++)
	{
		ch_st_prot(SP + i);
		stack_loc(SP + i) = bytes[i];
		st_fl(SP + i);
	}
}
#endif /* NOFLOAT */

#ifdef LOGGING

static void warn_stbits(ptr addr, size n)
{
	int or_bits = 0;
	int and_bits = 0xff;

	while (n--)
	{
		or_bits |= st_sh(addr);
		and_bits &= st_sh(addr);
		addr++;
	}

	if (or_bits != and_bits)
	{
		/* no use trying to diagnose */
		warningcont(WWASMISC);
		return;
	}
	if (or_bits == 0)
		warningcont(WWASUND);
	if (or_bits & SH_INT)
		warningcont(WWASINT);
	if (or_bits & SH_FLOAT)
		warningcont(WWASFLOAT);
	if (or_bits & SH_DATAP)
		warningcont(WWASDATAP);
	if (or_bits & SH_INSP)
		warningcont(WWASINSP);
}

static void st_clear_area(ptr from, ptr to)
{
	/* includes both *from and *to (since ML+1 is unexpressible).
	   Guest addresses run downward, host indexes upward, so the area is
	   cleared without any pointer arithmetic on guest values. */
	size_t i;

	if (from < to || from > ML || to > ML)
	{
		return;
	}
	for (i = st_stack_index(from); i <= st_stack_index(to); i++)
	{
		stack_sh[i] = UNDEFINED;
	}
}

#endif /* LOGGING */
