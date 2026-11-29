/*
  (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/* $Id$ */

#include "flt_misc.h"
#include <em_arith.h>

void flt_arith2flt(arith n, flt_arith *e, int uns)
{
	/*	Convert the arith "n" to a flt_arith "e".
	*/

	unsigned arith magnitude = (unsigned arith)n;

	flt_status = 0;
	if (!uns && n < 0) {
		e->flt_sign = 1;
		/* LONG_MIN has no positive signed counterpart. */
		magnitude = -magnitude;
	}
	else	e->flt_sign = 0;
	if (sizeof(arith) == 4) {
		e->m1 = 0; e->m2 = magnitude;
	}
	else {
		/* assuming sizeof(arith) >= 8 */
		e->m1 = (magnitude >> 16) >> 16;
		e->m2 = magnitude;
	}
	if (n == 0) {
		e->flt_exp = 0;
		return;
	}
	e->flt_exp = 63;
		
	flt_nrm(e);
}
