/** @file
    Startup routines.
*/

/* $Id$ */

#include <stdio.h>
#include <string.h>

#include "em_abs.h"
#include "logging.h"
#include "global.h"
#include "segment.h"
#include "log.h"
#include "rsb.h"
#include "fra.h"
#include "read.h"
#include "stack.h"
#include "text.h"
#include "data.h"
#include "alloc.h"
#include "warn.h"
#include "mem.h"
#include "m_sigtrp.h"
#include "int_io.h"
#include "shadow.h"
#include "trap.h"
#include "read.h"
#include "whatever.h"

/****************************************************************
 *	The EM-machine is not implemented as a contiguous			*
 *	piece of memory. Instead there are a number of				*
 *	"floating" pieces of memory, each representing a			*
 *	specific part of the machine. There are separate			*
 *	allocations for:											*
 *		- stack and local area (stack),							*
 *		- heap area & global data area (data),					*
 *		- program text & procedure descriptors (text).			*
 *	The names in parenthesis are the names of the global		*
 *	variables used within our program, pointing to				*
 *	the beginning of such an area. The sizes of the global		*
 *	data area and the program text can be determined			*
 *	once and for all in the "rd_header" routine.				*
 ****************************************************************/

#ifndef environ
extern char** environ;
#endif

static size alignedstrlen(char* s);
static ptr storestring(ptr addr, char* s);
static void store_startup(ptr base, size env_bytes, char* const* env, size arg_bytes,
    int ac, char* const* av);

char* load_name;

void init(int ac, char** av)
{
	char** p;
	size env_vec_size; /* size of environ vector */
	size arg_vec_size; /* size of argument vector */
	size string_size = 0; /* total size arg, env, strings */
	ptr ARGB;

	init_ofiles(1); /* Initialize all output files */
	init_signals();

	/* Read the load file header, to obtain wsize and psize */
	load_name = av[0];
	rd_open(load_name); /* Open object file */

	rd_header(); /* Read in load file header */

	/* Initialize wsize- and psize-dependent variables */

	init_rsb();
	i_minsw = (wsize == 2) ? I_MINS2 : I_MINS4;
	i_maxsw = (wsize == 2) ? I_MAXS2 : I_MAXS4;
	i_maxuw = (wsize == 2) ? I_MAXU2 : I_MAXU4;
	max_addr = i2p(((psize == 2) ? I_MAXU2 : I_MAXS4) / wsize * wsize) - 1;
	min_off = (psize == 2) ? (-MAX_OFF2 - 1) : (-MAX_OFF4 - 1);
	max_off = (psize == 2) ? MAX_OFF2 : MAX_OFF4;

	/* Determine nr of bytes, needed to store arguments/environment */

	env_vec_size = 0; /* length of environ vector copy */
	for (p = environ; *p != (char*)0; p++)
	{
		string_size += alignedstrlen(*p);
		env_vec_size += psize;
	}
	env_vec_size += psize; /* terminating zero */

	arg_vec_size = 0; /* length of argument vector copy */
	for (p = av; *p != (char*)0; p++)
	{
		string_size += alignedstrlen(*p);
		arg_vec_size += psize;
	}
	arg_vec_size += psize; /* terminating zero */

	/* One pseudo-register */
	ARGB = i2p(SZDATA); /* command arguments base */
	if (ARGB > max_addr
	    || (ptr)(arg_vec_size + env_vec_size + string_size) > max_addr - ARGB)
		fatal("Startup arguments exceed address space");

	/* Initialize segments */
	init_text();
	init_data(ARGB + arg_vec_size + env_vec_size + string_size);
	init_stack();
	init_FRA();
	init_AB_list();

	/* Initialize trap registers */
	TrapPI = 0; /* set Trap Procedure Identifier */
	OnTrap = TR_ABORT; /* there cannot be a trap handler yet*/
	IgnMask = PreIgnMask; /* copy Ignore Mask from preset */

	/* Initialize Exit Status */
	ES_def = UNDEFINED; /* set Exit Status illegal */

	/* Read partitions */

	rd_text();
	rd_gda();
	rd_proctab();

	rd_close();

	/* Set up the arguments and environment */
	store_startup(ARGB, env_vec_size, environ, arg_vec_size, ac, av);
}

/* Reserve space before writing guest bytes. The reader independently caps
 * the original GDA; this allowance includes both vectors and padding. */
#define WIDE_STARTUP_LIMIT 4096

size wide_startup_size(int ac, char** av)
{
	size remaining = WIDE_STARTUP_LIMIT - 2 * psize; /* two null slots */
	if (ac < 1 || ac > remaining / psize)
		fatal("EM44W shared: startup argument data budget exhausted");
	remaining -= ac * psize;
	for (int i = 0; i < ac; i++)
	{
		size len = 0;
		while (len < remaining && av[i][len])
			len++;
		if (len == remaining)
			fatal("EM44W shared: startup argument data budget exhausted");
		/* Both remaining and the vector slots are whole words. */
		remaining -= (len + wsize) / wsize * wsize;
	}
	return WIDE_STARTUP_LIMIT - remaining;
}

void init_wide_startup(ptr base, int ac, char** av)
{
	/* The restricted mode never exposes the host environment to the image. */
	char* const empty_env[] = {NULL};
	store_startup(base, psize, empty_env, (ac + 1) * psize, ac, av);
}

static ptr store_vector(ptr vecp, size bytes, char* const* strings)
{
	ptr strp = vecp + bytes;
	for (; *strings; strings++, vecp += psize)
	{
		dt_stdp(vecp, strp);
		strp = storestring(strp, *strings);
	}
	dt_stdp(vecp, i2p(0));
	return strp;
}

static void store_startup(ptr base, size env_bytes, char* const* env, size arg_bytes,
    int ac, char* const* av)
{
	dppush(base);
	ptr argv_base = store_vector(base, env_bytes, env);
	dppush(argv_base);
	store_vector(argv_base, arg_bytes, av);
	wpush((long)ac); /* AB offsets: argc 0, argv wsize, envp wsize + psize */
}

static size alignedstrlen(char* s)
{
	size len = strlen(s) + 1;

	return (len + wsize - 1) / wsize * wsize;
}

static ptr storestring(ptr addr, char* s)
{
	/*	Store string, aligned to a fit multiple of wsize bytes.
	    Return first address on a wordsize boundary after string.
	*/
	size oldlen = strlen(s) + 1;
	size newlen = ((oldlen + wsize - 1) / wsize) * wsize;
	long i;

	LOG(("@g6 storestring(%lu, %s), oldlen = %ld, newlen = %ld", addr, s, oldlen, newlen));
	ch_in_data(addr, newlen);
	ch_aligned(addr, newlen);

	/* copy data of source string */
	for (i = 0; i < oldlen; i++)
	{
		data_loc(addr + i) = *s++;
		dt_int(addr + i);
	}
	/* pad until newlen */
	for (; i < newlen; i++)
	{
		data_loc(addr + i) = (char)0;
		dt_int(addr + i);
	}
	return (addr + i);
}
