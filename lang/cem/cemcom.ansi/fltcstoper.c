/*
 * (c) copyright 1989 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */
/*	C O N S T A N T   E X P R E S S I O N   H A N D L I N G		*/
/*	  F O R   F L O A T I N G   P O I N T   N U M B E R S		*/

#include <stddef.h>
#include <stdbool.h>
#include <assert.h>
#include "parameters.h"
#include <alloc.h>
#include <flt_arith.h>
#include "fltcstoper.h"
#include "arith.h"
#include "type.h"
#include "label.h"
#include "expr.h"
#include "sizes.h"
#include "Lpars.h"
#include "LLlex.h"
#include "error.h"

extern int ResultKnown;

int flt_dbl_bits; /* 0: IEEE */
int flt_unordered_compare; /* -Vn1: C runtime comparison helpers available;
			    * -Vn2: cmf gives a positive value if one is a NaN */

void fltcstround(struct expr* expr)
{
	/*	The constant expr is rounded to the precision of its type, as
	    the target would have it: 4-byte and 8-byte types are IEEE
	    single and double (with their subnormal numbers), unless -Vm
	    gave the mantissa bits of a non-IEEE 8-byte type (no subnormal
	    numbers then). Other sizes are left alone.
	*/
	int size = (int)expr->ex_type->tp_size;
	flt_arith* value = &expr->FL_ARITH;

	switch (size)
	{
		case 4:
			if (flt_dbl_bits)
				flt_rnd(&expr->FL_ARITH, 24, -16384);
			else
				flt_rnd(&expr->FL_ARITH, 24, -126);
			break;
		case 8:
			if (flt_dbl_bits)
				flt_rnd(&expr->FL_ARITH, flt_dbl_bits, -16384);
			else
				flt_rnd(&expr->FL_ARITH, 53, -1022);
			break;
	}
	/* Check after rounding as well as for an already-special operand:
	 * rounding a finite value can overflow the internal exponent range.
	 */
	if (!flt_isfinite(value))
	{
		if (flt_dbl_bits || (size != 4 && size != 8))
			expr_error(expr, "IEEE special value is not supported by this floating-point format");
		return;
	}
	/* Overflow belongs to the source type before a subsequent conversion.
	 * For example, widening 1.0e39f must widen infinity, not recover the
	 * finite decimal value in double precision. Rounding can also carry
	 * the largest exponent into the infinity range.
	 */
	if (!flt_dbl_bits && !flt_iszero(value)
	    && ((size == 4 && value->flt_exp > 127)
	        || (size == 8 && value->flt_exp > 1023)))
	{
		if (!ResultKnown)
			expr_warning(expr, "floating point constant exceeds target range");
		flt_setinf(value, value->flt_sign);
	}
}

void fltcstbin(struct expr** expp, int oper, struct expr* expr)
{
	/*	The operation oper is performed on the constant
	    expressions *expp(ld) and expr(ct), and the result restored in
	    *expp.
	*/
	flt_arith o1, o2;
	int compar = 0;
	int cmpval = 0;

	o1 = (*expp)->FL_ARITH;
	o2 = expr->FL_ARITH;

	assert(is_fp_cst(*expp) && is_fp_cst(expr));
	switch (oper)
	{
		case '*':
			flt_mul(&o1, &o2, &o1);
			break;
		case '/':
			flt_div(&o1, &o2, &o1);
			break;
		case '+':
			flt_add(&o1, &o2, &o1);
			break;
		case '-':
			flt_sub(&o1, &o2, &o1);
			break;
		case '<':
		case '>':
		case LESSEQ:
		case GREATEREQ:
		case EQUAL:
		case NOTEQUAL:
			compar++;
			cmpval = flt_cmp(&o1, &o2);
			if (cmpval == FLT_UNORDERED)
			{
				/* NaN compares unequal to every value, including itself.
				 * All four ordered comparisons are false.
				 */
				cmpval = oper == NOTEQUAL;
				break;
			}
			switch (oper)
			{
				case '<':
					cmpval = (cmpval < 0);
					break;
				case '>':
					cmpval = (cmpval > 0);
					break;
				case LESSEQ:
					cmpval = (cmpval <= 0);
					break;
				case GREATEREQ:
					cmpval = (cmpval >= 0);
					break;
				case EQUAL:
					cmpval = (cmpval == 0);
					break;
				case NOTEQUAL:
					cmpval = (cmpval != 0);
					break;
			}
			break;
		default:
			/* in case of situations like a += 3.0; where a undefined */
			flt_status = 0;
			break;
	}

	switch (flt_status)
	{
		case 0:
		case FLT_UNFL: /* ignore underflow */
			break;
		case FLT_OVFL:
			if (!ResultKnown)
				expr_warning(expr, "floating point overflow on %s", symbol2str(oper));
			break;
		case FLT_DIV0:
			if (!ResultKnown)
				expr_warning(expr, "division by 0.0");
			break;
		case FLT_INVALID:
			/* The shared arithmetic returns a quiet NaN for invalid IEEE
			 * operations such as 0/0 or infinity - infinity.
			 */
			if (!ResultKnown)
				expr_warning(expr, "invalid floating point operation on %s", symbol2str(oper));
			break;
		default: /* there can't be another status */
			crash("(fltcstoper) bad status");
	}
	if (compar)
	{
		fill_int_expr(*expp, (arith)cmpval, INT);
	}
	else
	{
		if (flt_dbl_bits && !flt_isfinite(&o1))
		{
			/* Legacy floating formats do not inherit IEEE values. Keep
			 * the operation for their runtime; static use is nonconstant.
			 */
			*expp = new_oper((*expp)->ex_type, *expp, oper, expr);
			return;
		}
		(*expp)->FL_ARITH = o1;
		fltcstround(*expp);
	}
	(*expp)->ex_flags |= expr->ex_flags;
	(*expp)->ex_flags &= ~EX_PARENS;
	free_expression(expr);
}
