/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */
/*	C O N S T A N T   E X P R E S S I O N   H A N D L I N G		*/

#include <stddef.h>
#include <stdbool.h>
#include <assert.h>
#include "cstoper.h"
#include "parameters.h"
#include <flt_arith.h>
#include "arith.h"
#include "type.h"
#include "label.h"
#include "expr.h"
#include "sizes.h"
#include "align.h"
#include "Lpars.h"
#include "error.h"

/* full_mask[1] == 0XFF, full_mask[2] == 0XFFFF, .. */
writh full_mask[MAXSIZE + 1];
#ifndef NOCROSS
arith max_int; /* maximum integer on target machine	*/
arith max_unsigned; /* maximum unsigned on target machine	*/
#endif /* NOCROSS */
extern int ResultKnown, InSizeof;

static void invalid_constant(struct expr* expr, char* message)
{
	/* An unevaluated operand still needs a harmless value for type checking,
	 * but must never execute invalid host arithmetic while being folded. */
	if (ResultKnown || InSizeof)
		expr_warning(expr, "%s", message);
	else
		expr_error(expr, "%s", message);
}

void check_shift_count(struct expr* value, struct expr* count)
{
	/* Check before ch3bin narrows the count to target int. Otherwise, e.g.
	 * 4294967296ULL becomes zero on a 32-bit target and hides the error. */
	if (is_cp_cst(count)
	    && (unsigned writh)count->VL_VALUE >= (unsigned writh)value->ex_type->tp_size * 8)
	{
		invalid_constant(count, "shift count outside target type width");
		count->VL_VALUE = 0;
	}
}

void cstbin(struct expr** expp, int oper, struct expr* expr)
{
	/*	The operation oper is performed on the constant
	    expressions *expp(ld) and expr(ct), and the result restored in
	    *expp.
	*/
	unsigned writh o1 = (unsigned writh)(*expp)->VL_VALUE;
	unsigned writh o2 = (unsigned writh)expr->VL_VALUE;
	int uns = (*expp)->ex_type->tp_unsigned;
	int size = (int)(*expp)->ex_type->tp_size;

	assert(is_ld_cst(*expp) && is_cp_cst(expr));
	if (size <= 0 || size > MAXSIZE || size > (int)sizeof(writh))
	{
		(*expp)->ex_flags |= expr->ex_flags;
		(*expp)->ex_flags &= ~EX_PARENS;
		free_expression(expr);
		return;
	}
	switch (oper)
	{
		case '*':
			o1 *= o2;
			break;
		case '/':
			if (o2 == 0)
			{
				invalid_constant(expr, "division by 0");
				break;
			}
			if (!uns && (writh)o2 == -1
			    && o1 == ~((unsigned writh)full_mask[size] >> 1))
			{
				invalid_constant(expr, "overflow in signed constant division");
				break;
			}
			if (uns)
				o1 /= o2;
			else
				o1 = (unsigned writh)((writh)o1 / (writh)o2);
			break;
		case '%':
			if (o2 == 0)
			{
				invalid_constant(expr, "modulo by 0");
				break;
			}
			if (!uns && (writh)o2 == -1
			    && o1 == ~((unsigned writh)full_mask[size] >> 1))
			{
				invalid_constant(expr, "overflow in signed constant remainder");
				break;
			}
			if (uns)
				o1 %= o2;
			else
				o1 = (unsigned writh)((writh)o1 % (writh)o2);
			break;
		case '+':
			o1 += o2;
			break;
		case '-':
			o1 -= o2;
			break;
		case LEFT:
			if (o2 >= (unsigned writh)size * 8)
			{
				invalid_constant(expr, "shift count outside target type width");
				break;
			}
			o1 <<= o2;
			break;
		case RIGHT:
			if (o2 >= (unsigned writh)size * 8)
			{
				invalid_constant(expr, "shift count outside target type width");
				break;
			}
			if (o2 == 0)
				break;
			if (uns)
				o1 >>= o2;
			else
				o1 = (unsigned writh)((writh)o1 >> (writh)o2);
			break;
		case '<':
		{
			writh tmp = o1;

			o1 = o2;
			o2 = tmp;
		}
			/* Fall through */
		case '>':
			if (uns)
				o1 = o1 > o2;
			else
				o1 = (writh)o1 > (writh)o2;
			break;
		case LESSEQ:
		{
			writh tmp = o1;

			o1 = o2;
			o2 = tmp;
		}
			/* Fall through */
		case GREATEREQ:
			if (uns)
				o1 = o1 >= o2;
			else
				o1 = (writh)o1 >= (writh)o2;
			break;
		case EQUAL:
			o1 = o1 == o2;
			break;
		case NOTEQUAL:
			o1 = o1 != o2;
			break;
		case '&':
			o1 &= o2;
			break;
		case '|':
			o1 |= o2;
			break;
		case '^':
			o1 ^= o2;
			break;
	}
	(*expp)->VL_VALUE = (writh)o1;
	cut_size(*expp);
	(*expp)->ex_flags |= expr->ex_flags;
	(*expp)->ex_flags &= ~EX_PARENS;
	free_expression(expr);
}

void cut_size(struct expr* expr)
{
	/*	The constant value of the expression expr is made to
	    conform to the size of the type of the expression.
	*/
	writh o1 = expr->VL_VALUE;
	int uns = expr->ex_type->tp_unsigned;
	int size = (int)expr->ex_type->tp_size;

	assert(expr->ex_class == Value);
	if (size <= 0 || size > MAXSIZE || size > (int)sizeof(o1))
		return;
	if (expr->ex_type->tp_fund == POINTER)
	{
		/* why warn on "ptr-3" ?
		   This quick hack fixes it
		*/
		uns = 0;
	}
	if (uns)
	{
		if (o1 & ~full_mask[size])
			if (!ResultKnown)
				expr_warning(expr, "overflow in unsigned constant expression");
		o1 &= full_mask[size];
	}
	else
	{
		int nbits = (int)(sizeof(o1) - size) * 8;
		writh remainder = o1 & ~full_mask[size];

		if (remainder != 0 && remainder != ~full_mask[size])
			if (!ResultKnown)
				expr_warning(expr, "overflow in constant expression");
		/* sign extend; shift left unsigned (a negative << is undefined) */
		o1 = (writh)((unsigned writh)o1 << nbits) >> nbits;
	}
	expr->VL_VALUE = o1;
}

static void check_int_size(const char* name, arith sz)
{
	if (sz < 1 || sz > MAXSIZE || sz > (arith)sizeof(writh))
		fatal("invalid %s size %ld", name, (long)sz);
}

void init_cst(void)
{
	int i = 0;
	unsigned writh bt = 0;

	while (!((writh)bt < 0))
	{
		bt = (bt << 8) + 0377, i++;
		if (i > MAXSIZE)
			fatal("array full_mask too small for this machine");
		full_mask[i] = bt;
	}
	/* signed comparison; lnglng_size might be -1 */
	if (long_size > (arith)sizeof(writh) || lnglng_size > (arith)sizeof(writh))
		fatal("sizeof(writh) insufficient on this machine");
	check_int_size("short", short_size);
	check_int_size("word", word_size);
	check_int_size("int", int_size);
	check_int_size("long", long_size);
	check_int_size("pointer", pointer_size);
	if (lnglng_size != (arith)-1)
		check_int_size("long long", lnglng_size);
	if (float_size < 1 || float_size > 64 || double_size < 1 || double_size > 64
	    || lngdbl_size < 1 || lngdbl_size > 64)
		fatal("invalid floating-point type size");
	if (short_align < 1 || word_align < 1 || int_align < 1 || long_align < 1
	    || lnglng_align < 1 || float_align < 1 || double_align < 1 || lngdbl_align < 1
	    || pointer_align < 1 || struct_align < 1 || union_align < 1)
		fatal("invalid type alignment");
#ifndef NOCROSS
	max_int = (arith)((unsigned writh)full_mask[(int)int_size] >> 1);
	max_unsigned = (arith)full_mask[(int)int_size];
#endif /* NOCROSS */
}
