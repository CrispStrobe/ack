/*
  (c) copyright 1989 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/* $Id$ */

#include <stdint.h>
#include "flt_misc.h"

void flt_div(flt_arith *e1,flt_arith *e2,flt_arith *res)
{
	uint32_t result[2];
	uint32_t *rp;
	unsigned short u[9], v[5];
	int j;
	unsigned short *u_p = u;
	int maxv = 4;
	flt_arith cpe1 = *e1;
	int sign = e1->flt_sign ^ e2->flt_sign;
	int exponent;

	flt_status = 0;
	if (flt_isnan(e1) || flt_isnan(e2)) {
		*res = flt_isnan(e1) ? *e1 : *e2;
		return;
	}
	if ((flt_iszero(e1) && flt_iszero(e2)) ||
	    (flt_isinf(e1) && flt_isinf(e2))) {
		flt_setnan(res, 0);
		flt_status = FLT_INVALID;
		return;
	}
	if (flt_isinf(e1)) {
		flt_setinf(res, sign);
		return;
	}
	if (flt_isinf(e2) || flt_iszero(e1)) {
		flt_setzero(res, sign);
		return;
	}
	if (flt_iszero(e2)) {
		flt_setinf(res, sign);
		flt_status = FLT_DIV0;
		return;
	}
	exponent = (int)e1->flt_exp - e2->flt_exp;
	/* Normalization can lower this exponent by one, never raise it. */
	if (exponent > EXT_MAX || exponent <= EXT_MIN) {
		if (exponent > EXT_MAX) {
			flt_setinf(res, sign);
			flt_status = FLT_OVFL;
		}
		else {
			flt_setzero(res, sign);
			flt_status = FLT_UNFL;
		}
		return;
	}
	res->flt_sign = sign;
	res->flt_exp = exponent;

	u[4] = (e1->m2 & 1) << 15;
	flt_b64_sft(&(cpe1.flt_mantissa),1);
	flt_split(&cpe1, u);
	u[5] = 0; u[6] = 0; u[7] = 0;
	flt_split(e2, &v[1]);
	while (! v[maxv]) maxv--;
	result[0] = 0;
	result[1] = 0;
	rp = result;

	/*
	 * Use an algorithm of Knuth (The art of programming, Seminumerical
	 * algorithms), to divide u by v. u and v are both seen as numbers
	 * with base 65536. 
	 */
	for (j = 0; j <= 3; j++, u_p++) {
		uint32_t q_est, temp;

		if (j == 2) rp++;
		if (u_p[0] == 0 && u_p[1] < v[1]) continue;
		temp = ((uint32_t)u_p[0] << 16) + u_p[1];
		if (u_p[0] >= v[1]) {
			q_est = 0x0000FFFFUL;
		}
		else if (v[1] == 1) {
			q_est = temp;
		}
		else {
			q_est = temp / v[1];
		}
		temp -= q_est * v[1];
		while (!(temp&0xFFFF0000) &&
		       v[2]*q_est > (temp<<16)+u_p[2]) {
			q_est--;
			temp += v[1];
		}
		/*	Now, according to Knuth, we have an estimate of the
			quotient, that is either correct or one too big, but
			almost always correct.
		*/
		if (q_est != 0)  {
			int i;
			uint32_t k = 0;
			int borrow = 0;

			for (i = maxv; i > 0; i--) {
				uint32_t tmp = q_est * v[i] + k + borrow;
				unsigned short md = tmp & 0xFFFF;

				borrow = (md > u_p[i]);
				u_p[i] -= md;
				k = (tmp >> 16) & 0xFFFF;
			}
			k += borrow;
			borrow = u_p[0] < k;
			u_p[0] -= k;

			if (borrow) {
				/* So, this does not happen often; the estimate
				   was one too big; correct this
				*/
				q_est--;
				borrow = 0;
				for (i = maxv; i > 0; i--) {
					uint32_t tmp
					    = v[i]+(uint32_t)u_p[i]+borrow;

					u_p[i] = tmp & 0xFFFF;
					borrow = (tmp >> 16) & 0xFFFF;
				}
				u_p[0] += borrow;
			}
			*rp |= (j & 1) ? q_est : (q_est<<16);
		}
	}
	res->m1 = result[0];
	res->m2 = result[1];
	/* a remainder as a sticky lowest bit (rounding to odd), so that
	   flt_rnd() can round the quotient once more correctly */
	for (j = 0; j < 8; j++) {
		if (u[j]) {
			res->m2 |= 1;
			break;
		}
	}

	flt_nrm(res);
	flt_chk(res);
}
