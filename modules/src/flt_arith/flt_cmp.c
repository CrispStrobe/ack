/*
  (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/* $Id$ */

#include "flt_misc.h"

int flt_cmp(flt_arith *e1, flt_arith *e2)
{
	int magnitude;

	flt_status = 0;
	if (flt_isnan(e1) || flt_isnan(e2)) return FLT_UNORDERED;
	if (flt_iszero(e1) && flt_iszero(e2)) return 0;
	if (e1->flt_sign != e2->flt_sign) return e1->flt_sign ? -1 : 1;
	if (flt_isinf(e1) || flt_isinf(e2))
		magnitude = flt_isinf(e1) ? !flt_isinf(e2) : -1;
	else if (flt_iszero(e1) || flt_iszero(e2))
		magnitude = flt_iszero(e1) ? -1 : 1;
	else if (e1->flt_exp != e2->flt_exp)
		magnitude = e1->flt_exp > e2->flt_exp ? 1 : -1;
	else if (e1->m1 != e2->m1)
		magnitude = e1->m1 > e2->m1 ? 1 : -1;
	else if (e1->m2 != e2->m2)
		magnitude = e1->m2 > e2->m2 ? 1 : -1;
	else magnitude = 0;
	return e1->flt_sign ? -magnitude : magnitude;
}
