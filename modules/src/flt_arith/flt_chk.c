/*
  (c) copyright 1989 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/* $Id$ */

#include "flt_misc.h"

int	flt_status = 0;

int flt_isfinite(const flt_arith *e)
{
	return e->flt_exp != FLT_SPECIAL_EXP;
}

int flt_isinf(const flt_arith *e)
{
	return !flt_isfinite(e) && (e->m1 | e->m2) == 0;
}

int flt_isnan(const flt_arith *e)
{
	return !flt_isfinite(e) && (e->m1 | e->m2) != 0;
}

int flt_iszero(const flt_arith *e)
{
	return flt_isfinite(e) && (e->m1 | e->m2) == 0;
}

void flt_setzero(flt_arith *e, int sign)
{
	e->flt_sign = !!sign;
	e->flt_exp = 0;
	e->m1 = e->m2 = 0;
}

void flt_setinf(flt_arith *e, int sign)
{
	flt_setzero(e, sign);
	e->flt_exp = FLT_SPECIAL_EXP;
}

void flt_setnan(flt_arith *e, int sign)
{
	flt_setinf(e, sign);
	e->m1 = 0x40000000;
}

void
flt_chk(flt_arith* e)
{
	if (!flt_isfinite(e)) return;
	if (e->flt_exp >= EXT_MAX) {
		flt_status = FLT_OVFL;
		flt_setinf(e, e->flt_sign);
	}
	else if (e->flt_exp <= EXT_MIN) {
		flt_status = FLT_UNFL;
		flt_setzero(e, e->flt_sign);
	}
}
