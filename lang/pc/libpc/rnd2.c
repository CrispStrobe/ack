/* $Id$ */
/*
 * (c) copyright 1983 by the Vrije Universiteit, Amsterdam, The Netherlands.
 *
 *          This product is part of the Amsterdam Compiler Kit.
 *
 * Permission to use, sell, duplicate or disclose this software must be
 * obtained in writing. Requests for such permissions may be sent to
 *
 *      Dr. Andrew S. Tanenbaum
 *      Wiskundig Seminarium
 *      Vrije Universiteit
 *      Postbox 7161
 *      1007 MC Amsterdam
 *      The Netherlands
 *
 */

/* Turbo Pascal random and randomize.
 *
 * A linear congruential generator: the same sequence as Turbo Pascal's is
 * not reproduced, only the contract (random(n) is in [0, n), random is in
 * [0, 1)) and the repeatability after seeding with a constant.
 */

#include <time.h>
#include <unistd.h>
#include "pc.h"

static unsigned long seed;

void _rndize(void)
{
	seed = (unsigned long) time((time_t*) 0);
	/* mix in the process number, so that programs started in the same
	 * second still differ; cpm has no real clock */
	seed = seed * 1103515245UL + (unsigned long) getpid() + 12345UL;
	if (seed == 0)
		seed = 1;
}

static unsigned long next(void)
{
	seed = seed * 1103515245UL + 12345UL;
	return (seed >> 16) & 0x7fffUL;
}

/* random(n): 0 <= result < n */
int _rndm(int n)
{
	if (n <= 0)
		return 0;
	/* next() is at most 0x7fff: an unsigned int takes it on every
	 * target, and the remainder needs no 32-bit division (which the
	 * 8-bit targets would link for it) */
	return (int) ((unsigned) next() % (unsigned) n);
}

#ifdef __i51
extern unsigned _pc_rndrem(unsigned divisor, unsigned value);

int _rndmt(int n)
{
	if (n <= 0)
		return 0;
	return (int) _pc_rndrem((unsigned) n, (unsigned) next());
}
#endif

/* random: 0 <= result < 1 */
double _rndr(void)
{
	return (double) next() / 32768.0;
}
