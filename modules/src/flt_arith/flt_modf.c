/*
  (c) copyright 1989 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/* $Id$ */

#include "flt_misc.h"

void flt_modf(flt_arith *e, flt_arith *ipart, flt_arith *fpart)
{
	flt_arith value = *e;
	flt_status = 0;
	e = &value;
	if (flt_isnan(e)) {
		*ipart = *fpart = *e;
		return;
	}
	if (flt_isinf(e) || flt_iszero(e)) {
		*ipart = *e;
		flt_setzero(fpart, e->flt_sign);
		return;
	}
	if (e->flt_exp < 0) {
		*fpart = *e;
		flt_setzero(ipart, e->flt_sign);
		return;
	}
	if (e->flt_exp >= 63) {
		flt_setzero(fpart, e->flt_sign);
		*ipart = *e;
		return;
	}
	*ipart = *e;
	/* "loose" low order bits */
	flt_b64_sft(&(ipart->flt_mantissa), 63 - e->flt_exp);
	flt_b64_sft(&(ipart->flt_mantissa), e->flt_exp - 63);
	flt_sub(e, ipart, fpart);
	fpart->flt_sign = e->flt_sign;
}
