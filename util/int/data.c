/** @file
    Data access routines
*/

/* $Id$ */

#include "em_abs.h"
#include "logging.h"
#include "nofloat.h"
#include "global.h"
#include "log.h"
#include "trap.h"
#include "warn.h"
#include "alloc.h"
#include "mem.h"
#include "ptrslot.h"
#include "shadow.h"

/** Initial heap size in bytes. */
#define HEAPSIZE 1000L

extern size maxheap; /* from main.c */

#ifdef LOGGING
char* data_sh; /* shadowbytes */
static void warn_dtbits(ptr, size);
static void dt_clear_area(ptr, ptr);
#endif /* LOGGING */

/** Initialize the heap with "hb" address. */
void init_data(ptr hb)
{
	HB = hb; /* set Heap Base */
	HP = HB; /* initialize Heap Pointer */
	HL = HB + HEAPSIZE; /* initialize Heap Limit */

	data = Malloc((size)p2i(HL), "data space");
#ifdef LOGGING
	data_sh = Malloc((size)p2i(HL), "shadowspace for data");
	dt_clear_area(i2p(0), HL);
#endif /* LOGGING */
}

/********************************************************
 *	EM-register division.				*
 ********************************************************
 *							*
 *	newHP(p)     - check and adjust HeapPointer.	*
 *							*
 ********************************************************/

/** Grows the heap space with the new heap pointer. */
void newHP(ptr ap)
{
	ptr p = ap;

	if (in_gda(p))
	{
		wtrap(WHPGDA, EHEAP);
	}
	if (in_stack(p))
	{
		wtrap(WHPSTACK, EHEAP);
	}
	if (!is_wordaligned(p))
	{
		wtrap(WHPODD, EHEAP);
	}
	if (maxheap > 0)
	{
		/* more than allowed on command line */
		if (p - HB > (ptr)maxheap)
		{
			warning(WEHEAP);
			trap(EHEAP);
		}
	}
	if (p > HL)
	{
		/* extend heap space */
		HL = i2p(allocfrac(p2i(p)) - 1);
		data = Realloc(data, (size)(p2i(HL) + 1), "heap space");
#ifdef LOGGING
		data_sh = Realloc(data_sh, (size)(p2i(HL) + 1), "shadowspace for heap");
#endif /* LOGGING */
	}

#ifdef LOGGING
	if (p > HP)
	{
		dt_clear_area(HP, p);
	}
#endif /* LOGGING */
	HP = p;
}

/************************************************************************
 *	Data store division.						*
 ************************************************************************
 *									*
 *	dt_stdp(addr, p)	- STore Data Pointer.			*
 *	dt_stn(addr, l, n)	- STore N byte integer.			*
 *	dt_stw(addr, l)		- STore wsize byte integer.		*
 *	dt_stf(addr, f, n)	- STore n byte Floating point number.	*
 *									*
 ************************************************************************/

static void dt_store_pointer(ptr addr, ptr ap, int instruction)
{
	unsigned char bytes[8];

	ch_in_data(addr, psize);
	ch_wordaligned(addr);
	/* Narrow stores keep only the low psize bytes. Stage them so each
	 * protection check still precedes its byte write and tag update. */
	if (!ptrslot_store(bytes, sizeof bytes, 0, psize, 1, ap))
		trap(EMEMFLT);
	for (size i = 0; i < psize; i++, addr++)
	{
		ch_dt_prot(addr);
		((unsigned char*)data)[addr] = bytes[i];
		if (instruction)
		{
			dt_ip(addr);
		}
		else
		{
			dt_dp(addr);
		}
	}
}

/** Store data pointer "ap" at address "addr". */
void dt_stdp(ptr addr, ptr ap)
{
	LOG(("@g6 dt_stdp(%lu, %lu)", addr, ap));
	dt_store_pointer(addr, ap, 0);
}

/** Store code pointer "ap" at address "addr". */
void dt_stip(ptr addr, ptr ap)
{
	LOG(("@g6 dt_stip(%lu, %lu)", addr, ap));
	dt_store_pointer(addr, ap, 1);
}

/** Store "n" byte integer "al" at address "addr". */
void dt_stn(ptr addr, long al, size n)
{
	int i;
	unsigned long u = (unsigned long)al;
#ifdef LOGGING
	/* a psize zero is ambiguous */
	int sh_flags = (al == 0 && n == psize) ? (SH_INT | SH_DATAP) : SH_INT;
#endif /* LOGGING */

	LOG(("@g6 dt_stn(%lu, %lu, %lu)", addr, (unsigned long)al, n));
	ch_in_data(addr, n);
	ch_aligned(addr, n);
	for (i = (int)n; i > 0; i--, addr++)
	{
		ch_dt_prot(addr);
		data_loc(addr) = (char)(u & 0xffUL);
#ifdef LOGGING
		dt_sh(addr) = sh_flags;
#endif /* LOGGING */
		u >>= 8;
	}
}

/** Store word sized integer "al" at address. */
void dt_stw(ptr addr, long al)
{
	int i;
	unsigned long u = (unsigned long)al;
#ifdef LOGGING
	/* a psize zero is ambiguous */
	int sh_flags = (al == 0 && wsize == psize) ? (SH_INT | SH_DATAP) : SH_INT;
#endif /* LOGGING */

	LOG(("@g6 dt_stw(%lu, %lu)", addr, (unsigned long)al));
	ch_in_data(addr, wsize);
	ch_wordaligned(addr);
	for (i = (int)wsize; i > 0; i--, addr++)
	{
		ch_dt_prot(addr);
		data_loc(addr) = (char)(u & 0xffUL);
#ifdef LOGGING
		dt_sh(addr) = sh_flags;
#endif /* LOGGING */
		u >>= 8;
	}
}

#ifndef NOFLOAT
/** Store a real value "f" or size "n" bytes at address "addr". */
void dt_stf(ptr addr, double f, size n)
{
	char* cp = (char*)&f;
	int i;
	float fl;

	LOG(("@g6 dt_stf(%lu, %g, %lu)", addr, f, n));
	ch_in_data(addr, n);
	ch_wordaligned(addr);
	if ((int)n == 4)
	{
		fl = f;
		cp = (char*)&fl;
	}
	for (i = (int)n; i > 0; i--, addr++)
	{
		ch_dt_prot(addr);
		data_loc(addr) = *cp++;
		dt_fl(addr);
	}
}
#endif /* NOFLOAT */

/************************************************************************
 *	Data load division.						*
 ************************************************************************
 *									*
 *	dt_lddp(addr)      - LoaD Data Pointer from data.		*
 *	dt_ldip(addr)      - LoaD Instruction Pointer from data.	*
 *	dt_ldu(addr, n)    - LoaD n Unsigned bytes from data.		*
 *	dt_lduw(addr)      - LoaD wsize Unsigned bytes from data.	*
 *	dt_lds(addr, n)    - LoaD n Signed bytes from data.		*
 *	dt_ldsw(addr)      - LoaD wsize Signed bytes from data.		*
 *									*
 ************************************************************************/

/* Call only after the guest span and its shadow have been checked. */
static ptr dt_load_pointer_bits(ptr addr)
{
	uint64_t bits = 0;
	if (!ptrslot_load((const unsigned char*)data, HP, addr, psize, 1, &bits))
		trap(EMEMFLT);
	return i2p(bits);
}

/** Load a data segment pointer located at address "addr". */
ptr dt_lddp(ptr addr)
{
	ptr p;

	LOG(("@g6 dt_lddp(%lu)", addr));

	ch_in_data(addr, psize);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_dt_set(addr, psize, SH_DATAP))
	{
		warning(WGDPEXP);
		warn_dtbits(addr, psize);
	}
#endif /* LOGGING */

	p = dt_load_pointer_bits(addr);
	LOG(("@g6 dt_lddp() returns %lu", p));
	return (p);
}

ptr dt_ldip(ptr addr)
{
	ptr p;

	LOG(("@g6 dt_ldip(%lu)", addr));

	ch_in_data(addr, psize);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_dt_set(addr, psize, SH_INSP))
	{
		warning(WGIPEXP);
		warn_dtbits(addr, psize);
	}
#endif /* LOGGING */

	p = dt_load_pointer_bits(addr);
	LOG(("@g6 dt_ldip() returns %lu", p));
	return (p);
}

/** Load an unsigned integer of "n" bytes from address "addr". */
unsigned long dt_ldu(ptr addr, size n)
{
	int i;
	unsigned long u = 0;

	LOG(("@g6 dt_ldu(%lu, %lu)", addr, n));

	ch_in_data(addr, n);
	ch_aligned(addr, n);
#ifdef LOGGING
	if (!is_dt_set(addr, n, SH_INT))
	{
		warning(n == 1 ? WGCEXP : WGIEXP);
		warn_dtbits(addr, n);
	}
#endif /* LOGGING */

	addr += n - 1;
	for (i = (int)n - 1; i >= 0; i--, addr--)
	{
		u = (u << 8) | btou(data_loc(addr));
	}
	LOG(("@g6 dt_ldu() returns %lu", u));
	return (u);
}

/** Load an unsigned integer of word size from address "addr". */
unsigned long dt_lduw(ptr addr)
{
	int i;
	unsigned long u = 0;

	LOG(("@g6 dt_lduw(%lu)", addr));

	ch_in_data(addr, wsize);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_dt_set(addr, wsize, SH_INT))
	{
		warning(WGIEXP);
		warn_dtbits(addr, wsize);
	}
#endif /* LOGGING */

	addr += wsize - 1;
	for (i = (int)wsize - 1; i >= 0; i--, addr--)
	{
		u = (u << 8) | btou(data_loc(addr));
	}
	LOG(("@g6 dt_lduw() returns %lu", u));
	return (u);
}

/** Load an integer of size "n" bytes from address "addr". */
long dt_lds(ptr addr, size n)
{
	int i;
	unsigned long ul;
	long l;

	LOG(("@g6 dt_lds(%lu, %lu)", addr, n));

	ch_in_data(addr, n);
	ch_aligned(addr, n);
#ifdef LOGGING
	if (!is_dt_set(addr, n, SH_INT))
	{
		warning(n == 1 ? WGCEXP : WGIEXP);
		warn_dtbits(addr, n);
	}
#endif /* LOGGING */

	addr += n - 2;
	ul = (unsigned long)(long)btos(data_loc(addr + 1));
	for (i = n - 2; i >= 0; i--, addr--)
	{
		ul = (ul << 8) | (unsigned long)btol(data_loc(addr));
	}
	l = (long)ul;
	LOG(("@g6 dt_lds() returns %lu", l));
	return (l);
}

/** Load a word size integer from address "addr". */
long dt_ldsw(ptr addr)
{
	int i;
	unsigned long ul;
	long l;

	LOG(("@g6 dt_ldsw(%lu)", addr));

	ch_in_data(addr, wsize);
	ch_wordaligned(addr);
#ifdef LOGGING
	if (!is_dt_set(addr, wsize, SH_INT))
	{
		warning(WGIEXP);
		warn_dtbits(addr, wsize);
	}
#endif /* LOGGING */

	addr += wsize - 2;
	ul = (unsigned long)(long)btos(data_loc(addr + 1));
	for (i = wsize - 2; i >= 0; i--, addr--)
	{
		ul = (ul << 8) | (unsigned long)btol(data_loc(addr));
	}
	l = (long)ul;
	LOG(("@g6 dt_ldsw() returns %lu", l));
	return (l);
}

/************************************************************************
 *	Data move division						*
 ************************************************************************
 *									*
 *	dt_mvd(d2, d1, n) - Move n bytes in data from d1 to d2.		*
 *	dt_mvs(d, s, n)   - Move n bytes from s in stack to d in data.	*
 *									*
 *	See st_mvs() in stack.c for a description.			*
 *									*
 ************************************************************************/

/** Move "n" bytes from "d1" to "d2". */
void dt_mvd(ptr d2, ptr d1, size n)
{
	int i;

	ch_in_data(d1, n);
	ch_wordaligned(d1);
	ch_in_data(d2, n);
	ch_wordaligned(d2);

	for (i = (int)n; i > 0; i--, d1++, d2++)
	{
		ch_dt_prot(d2);
		data_loc(d2) = data_loc(d1);
#ifdef LOGGING
		dt_sh(d2) = dt_sh(d1) & ~SH_PROT;
#endif /* LOGGING */
	}
}

/** Move "n" bytes from stack address "s" to data address "d". */
void dt_mvs(ptr d, ptr s, size n) /* s -> d */
{
	int i;

	ch_in_stack(s, n);
	ch_wordaligned(s);
	ch_in_data(d, n);
	ch_wordaligned(d);

	for (i = (int)n; i > 0; i--, d++, s++)
	{
		ch_dt_prot(d);
		ch_st_prot(s);
		data_loc(d) = stack_loc(s);
#ifdef LOGGING
		dt_sh(d) = st_sh(s) & ~SH_PROT;
#endif /* LOGGING */
	}
}

#ifdef LOGGING

static void warn_dtbits(ptr addr, size n)
{
	int or_bits = 0;
	int and_bits = 0xff;

	while (n--)
	{
		or_bits |= dt_sh(addr);
		and_bits &= dt_sh(addr);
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

void dt_clear_area(ptr from, ptr to)
{
	/* includes *from but excludes *to */
	ptr a;

	for (a = from; a < to; a++)
	{
		dt_undef(a);
	}
}

#endif /* LOGGING */
