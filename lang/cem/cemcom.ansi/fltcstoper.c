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

static int target_infinity(struct expr* expr)
{
	/* flt_arith has a wider exponent range than the target and has no
	 * infinity or NaN representation. Values beyond the target's range
	 * become infinities when emitted, and must not participate in further
	 * finite arithmetic here (for example, infinity times zero).
	 */
	if (flt_dbl_bits)
		return 0;
	if (expr->ex_type->tp_size == 4)
		return expr->FL_ARITH.flt_exp > 127;
	if (expr->ex_type->tp_size == 8)
		return expr->FL_ARITH.flt_exp > 1023;
	return 0;
}

void fltcstround(struct expr* expr)
{
	/*	The constant expr is rounded to the precision of its type, as
	    the target would have it: 4-byte and 8-byte types are IEEE
	    single and double (with their subnormal numbers), unless -Vm
	    gave the mantissa bits of a non-IEEE 8-byte type (no subnormal
	    numbers then). Other sizes are left alone.
	*/
	switch ((int)expr->ex_type->tp_size)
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
	if (target_infinity(*expp) || target_infinity(expr))
	{
		*expp = new_oper((*expp)->ex_type, *expp, oper, expr);
		return;
	}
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
			/* flt_div returns a large finite sentinel, even for 0/0.
			 * Preserve the operation for the target runtime instead of
			 * silently folding a NaN to infinity (or subsequent arithmetic
			 * to a finite value). Static initializers will be diagnosed as
			 * nonconstant until the compiler can represent IEEE specials.
			 */
			expr_warning(expr, "division by 0.0");
			*expp = new_oper((*expp)->ex_type, *expp, oper, expr);
			return;
		default: /* there can't be another status */
			crash("(fltcstoper) bad status");
	}
	if (compar)
	{
		fill_int_expr(*expp, (arith)cmpval, INT);
	}
	else
	{
		(*expp)->FL_ARITH = o1;
		fltcstround(*expp);
	}
	(*expp)->ex_flags |= expr->ex_flags;
	(*expp)->ex_flags &= ~EX_PARENS;
	free_expression(expr);
}
