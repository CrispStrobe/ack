#include    "parameters.h"
#include	"debug.h"

#include	<alloc.h>
#include	<assert.h>
#include	<em.h>
#include	<stdio.h>
#include	<stdlib.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"chk_expr.h"
#include	"def.h"
#include	"desig.h"
#include	"idf.h"
#include	"main.h"
#include	"misc.h"
#include	"node.h"
#include	"scope.h"
#include	"type.h"
#include	"code.h"
#include	"chk_expr.h"
#include	"tmpvar.h"
#include	"typequiv.h"
#include	"error.h"

void MarkDef(struct node *nd, unsigned short flags, int on)
{
	while (nd && nd->nd_class != Def)
	{
		if ((nd->nd_class == Arrsel) || (nd->nd_class == LinkDef))
			nd = nd->nd_left;
		else if (nd->nd_class == Arrow)
			nd = nd->nd_right;
		else
			break;
	}
	if (nd && (nd->nd_class == Def))
	{
		/* Turbo Pascal's "result": assigning either "result" or the
		 * function's own name sets both, avoiding spurious warnings.
		 */
		if ((flags & D_SET) && on
		    && (nd->nd_def == CurrentResultDef || (nd->nd_def->df_flags & D_RESULT))
		    && CurrentFuncDef != 0)
		{
			CurrentFuncDef->df_flags |= D_SET;
			if (CurrentResultDef != 0)
				CurrentResultDef->df_flags |= D_SET;
		}
		if ((flags & D_SET) && on && nd->nd_def == CurrentFuncDef
		    && CurrentResultDef != 0)
			CurrentResultDef->df_flags |= D_SET;
		if ((flags & D_SET) && on && BlockScope != nd->nd_def->df_scope)
			nd->nd_def->df_flags |= D_SETINHIGH;
		if (on)
		{
			/*
			 if( (flags & D_SET) &&
			 (nd->nd_def->df_flags & D_WITH) )
			 node_warning(nd,
			 "variable \"%s\" already referenced in with",
			 nd->nd_def->df_idf->id_text);
			 */
			nd->nd_def->df_flags |= flags;
		}
		else
			nd->nd_def->df_flags &= ~flags;
	}
}

void AssertStat(struct node *expp, unsigned short line)
{
	struct desig dsr;

	if (!ChkExpression(expp))
	return;

	if (expp->nd_type != bool_type)
	{
		node_error(expp, "type of assertion should be boolean");
		return;
	}

	if (!options['a'] && !err_occurred)
	{
		dsr = InitDesig;
		CodeExpr(expp, &dsr, NO_LABEL);
		C_loc((arith) line);
		C_cal("_ass");
	}
}

static struct node *CopyNode(struct node *nd)
{
	/*	Copy an unchecked designator, so that "l op= r" can be turned
		into "l := l op r" without sharing nodes.
	 */
	struct node *cp;

	if (nd == NULLNODE)
		return NULLNODE;
	cp = MkNode(nd->nd_class, NULLNODE, NULLNODE, &nd->nd_token);
	*cp = *nd;
	cp->nd_left = CopyNode(nd->nd_left);
	cp->nd_right = CopyNode(nd->nd_right);
	return cp;
}

void AssignStat(struct node *left, struct node *right);

void CompoundStat(struct node *left, struct node *right, int op)
{
	/*	Turbo Pascal compound assignment: l op= r is l := l op r.
		The designator is copied before it is checked, so both sides
		are ordinary parses and the assignment does the checking.
	 */
	struct node *bin;

	bin = MkNode(Boper, CopyNode(left), right, &dot);
	bin->nd_symb = op;
	AssignStat(left, bin);
}

void AssignStat(struct node *left, struct node *right)
{
	if (CompoundOp)
	{
		int op = CompoundOp;

		CompoundOp = 0;
		CompoundStat(left, right, op);
		return;
	}

	if (!options['s'] && tstringlist_type && ChkTslAssign(left, right))
		return;

	/* ISO 10206 string slice assignment: s[lo..hi] := rhs */
	if (!options['s'] && left->nd_class == Arrsel && left->nd_right
	    && left->nd_right->nd_class == Link && left->nd_right->nd_symb == UPTO)
	{
		struct node *dst = left->nd_left;
		struct node *lo = left->nd_right->nd_left;
		struct node *hi = left->nd_right->nd_right;
		int ok = ChkLhs(dst);
		ok &= ChkExpression(lo);
		ok &= ChkExpression(hi);
		ok &= ChkExpression(right);
		if (ok)
		{
			struct type *dtp = BaseType(dst->nd_type);
			struct type *rtp2 = BaseType(right->nd_type);
			if (!IsTurboString(dtp))
				node_error(dst, "string variable expected for slice assignment");
			else if (!(IsTurboString(rtp2) || rtp2->tp_fund == T_STRINGCONST
			           || rtp2 == char_type || IsCharArray(rtp2)))
				node_error(right, "string expression expected for slice assignment");
			else if (!err_occurred)
			{
				MarkUsed(lo);
				MarkUsed(hi);
				MarkUsed(right);
				MarkDef(dst, D_SET, 1);
				CodeStrSliceAssign(dst, lo, hi, right);
			}
		}
		FreeNode(left);
		FreeNode(right);
		return;
	}

	struct type *ltp, *rtp;
	int retval = 0;
	struct desig dsr;

	if (!options['s'] && (right->nd_class == NameOrCall || right->nd_class == Xset))
	{
		retval = ChkLhs(left);
		ltp = left->nd_type;
		if (retval && (ltp->tp_fund & T_ROUTINE) && right->nd_class == NameOrCall)
		{
			if (ChkLinkOrName(right->nd_left))
			{
				right->nd_type = right->nd_left->nd_type;
				MarkUsed(right->nd_left);
			}
			else
				retval = 0;
		}
		else if (retval && IsDynArray(ltp) && right->nd_class == Xset)
		{
			/* FPC/Delphi dynamic array literal assignment: a := [e1, e2, ...] */
			struct node *p;
			struct type *etp = ltp->arr_elem;

			for (p = right->nd_right; p; p = p->nd_right)
			{
				struct node *el = p->nd_left;
				if (el->nd_class == Link && el->nd_symb == UPTO)
				{
					node_error(el, "range not allowed in dynamic array literal");
					retval = 0;
					break;
				}
				if (!ChkExpression(el))
				{
					retval = 0;
					continue;
				}
				MarkUsed(el);
				if (etp == int_type && el->nd_type == long_type)
				{
					p->nd_left = MkNode(IntReduc, NULLNODE, el, &dot);
					p->nd_left->nd_type = int_type;
					el = p->nd_left;
				}
				else if (etp == long_type && el->nd_type == int_type)
				{
					p->nd_left = MkNode(IntCoerc, NULLNODE, el, &dot);
					p->nd_left->nd_type = long_type;
					el = p->nd_left;
				}
				if (!TstAssCompat(etp, el->nd_type))
				{
					node_error(el, "type incompatibility in dynamic array literal");
					retval = 0;
				}
			}
			MarkDef(left, (unsigned short) D_SET, 1);
			if (!retval)
				return;
			if (left->nd_class == Def && (left->nd_def->df_flags & D_INLOOP))
			{
				node_error(left, "assignment to a control variable");
				return;
			}
			if (left->nd_class == Def && (left->nd_def->df_flags & D_CONSTPAR))
			{
				node_error(left, "assignment to a const parameter");
				return;
			}
			if (!err_occurred)
				CodeDynArrLit(left, right);
			FreeNode(left);
			FreeNode(right);
			return;
		}
		else
		{
			retval &= ChkExpression(right);
			MarkUsed(right);
		}
	}
	else
	{
		retval = ChkExpression(right);
		MarkUsed(right);
		retval &= ChkLhs(left);
	}

	ltp = left->nd_type;
	rtp = right->nd_type;

	MarkDef(left, (unsigned short) D_SET, 1);

	if (!retval)
		return;

	if (ltp == int_type && rtp == long_type)
	{
		right = MkNode(IntReduc, NULLNODE, right, &dot);
		right->nd_type = int_type;
	}
	else if (ltp == long_type && rtp == int_type)
	{
		right = MkNode(IntCoerc, NULLNODE, right, &dot);
		right->nd_type = long_type;
	}

	right = PcharConvert(right, ltp);
	rtp = right->nd_type;

	if (!TstAssCompat(ltp, rtp))
	{
		node_error(left, "type incompatibility in assignment");
		return;
	}

	if (left->nd_class == Def && (left->nd_def->df_flags & D_INLOOP))
	{
		node_error(left, "assignment to a control variable");
		return;
	}

	if (left->nd_class == Def && (left->nd_def->df_flags & D_CONSTPAR))
	{
		node_error(left, "assignment to a const parameter");
		return;
	}

	if (rtp == emptyset_type)
		right->nd_type = ltp;

	if (!err_occurred)
	{
		if (IsTurboString(ltp))
		{
			/* Turbo Pascal string assignment: truncating copy */
			CodeStrAssign(left, right);
		}
		else if (!options['s'] && IsCharArray(ltp)
		         && (rtp->tp_fund == T_STRINGCONST || rtp->tp_fund == T_CHAR
		             || IsTurboString(rtp)
		             || (IsCharArray(rtp) && (IsCharArray(ltp) != IsCharArray(rtp)
		                 || IsPacked(ltp) != IsPacked(rtp)))))
		{
			/* Assign string literal / char / ShortString / char array to array[lo..hi] of char */
			CodeCharArrAssign(left, right);
		}
		else if ((ltp->tp_fund & T_ROUTINE) && rtp == nil_type)
		{
			/* Procedural variable assigned nil: push two zero pointers */
			C_zer(2 * pointer_size);
			CodeDStore(left);
		}
		else
		{
			dsr = InitDesig;
			CodeExpr(right, &dsr, NO_LABEL);

			if ((rtp->tp_fund & (T_ARRAY | T_RECORD)) && !IsDynArray(rtp))
				CodeAddress(&dsr);
			else
			{
				CodeValue(&dsr, rtp);

				if (ltp == real_type && BaseType(rtp) == int_type)
					Int2Real(rtp->tp_size);

				RangeCheck(ltp, rtp);
			}
			CodeMove(&dsr, left, rtp);
		}
	}

	FreeNode(left);
	FreeNode(right);
}

void ProcStat(struct node *nd)
{
	if (!ChkCall(nd))
		return;

	if (nd->nd_class != Call)
	{
		node_error(nd, "procedure call expected");
		return;
	}

	if (nd->nd_type && options['s'])
	{
		node_error(nd, "procedure call expected");
		return;
	}
}

void ChkForStat(struct node *nd)
{
	struct def *df;
	struct node *left = nd->nd_left;
	struct node *right = nd->nd_right;
	int retvar = 0;

	retvar = ChkVariable(nd);
	if (left)
	{
		retvar &= ChkExpression(left);
		MarkUsed(left);
	}
	else
		retvar = 0;
	if (right)
	{
		retvar &= ChkExpression(right);
		MarkUsed(right);
	}
	else
		retvar = 0;
	if (!retvar)
		return;

	assert(nd->nd_class == Def);

	df = nd->nd_def;

	if (df->df_scope != BlockScope)
	{
		node_error(nd, "for loop: control variable must be local");
		return;
	}

	assert(df->df_kind == D_VARIABLE);

	if (df->df_scope != GlobalScope && df->var_off >= 0
			&& (options['s'] || (df->df_flags & (D_VARPAR | D_CONSTPAR))))
	{
		node_error(nd, "for loop: control variable can't be a parameter");
		MarkDef(nd, (unsigned short) (D_LOOPVAR | D_SET | D_USED), 1);
		return;
	}

	if (!(df->df_type->tp_fund & T_ORDINAL))
	{
		node_error(nd, "for loop: control variable must be ordinal");
		MarkDef(nd, (unsigned short) (D_LOOPVAR | D_SET | D_USED), 1);
		return;
	}

	if (!TstCompat(df->df_type, nd->nd_left->nd_type))
		node_error(nd,
				"for loop: initial value incompatible with control variable");

	if (!TstCompat(df->df_type, nd->nd_right->nd_type))
		node_error(nd,
				"for loop: final value incompatible with control variable");

	if (df->df_type == long_type)
		node_error(nd, "for loop: control variable can not be a long");

	if (df->df_flags & D_INLOOP)
		node_error(nd, "for loop: control variable already used");

	if (df->df_flags & D_CONSTPAR)
		node_error(nd, "for loop: control variable is a const parameter");

	if (df->df_flags & D_SETINHIGH)
		node_error(nd, "for loop: control variable already set in block");

	MarkDef(nd, (unsigned short) (D_LOOPVAR | D_INLOOP | D_SET | D_USED), 1);

	return;
}

void EndForStat(struct node *nd)
{
	struct def *df;

	if (nd->nd_class != Def || !(df = nd->nd_def) || df->df_kind != D_VARIABLE)
		return;

	if ((df->df_scope != BlockScope)
			|| (df->df_scope != GlobalScope && df->var_off >= 0
				&& (options['s'] || (df->df_flags & (D_VARPAR | D_CONSTPAR))))
			|| !(df->df_type->tp_fund & T_ORDINAL))
		return;

	MarkDef(nd, (unsigned short) (D_INLOOP | D_SET), 0);
}

arith CodeInitFor(struct node *nd, int priority)
{
	/* Push final-value, the value may only be evaluated
	 once, so generate a temporary for it, when not a constant.
	 */

	arith tmp;

	CodePExpr(nd);
	if (nd->nd_class != Value)
	{
		tmp = NewInt(priority);

		C_dup(int_size);
		C_stl(tmp);

		return tmp;
	}
	return (arith) 0;
}

void CodeFor(struct node *nd, int stepsize, label l1, label l2)
{
	/* Test if loop has to be done */
	if (stepsize == 1) /* TO */
		C_bgt(l2);
	else
		/* DOWNTO */
		C_blt(l2);

	/* Label at begin of the body */
	C_df_ilb(l1);

	RangeCheck(nd->nd_type, nd->nd_left->nd_type);
	CodeDStore(nd);
}

void CodeEndFor(struct node *nd, int stepsize, label l1, label l2, arith tmp2)
{
	/* Test if loop has to be done once more */
	CodePExpr(nd);
	C_dup(int_size);
	if (tmp2)
		C_lol(tmp2);
	else
		CodePExpr(nd->nd_right);
	C_beq(l2);

	/* Increment/decrement the control-variable */
	if (stepsize == 1) /* TO */
		C_inc();
	else
		/* DOWNTO */
		C_dec();
	C_bra(l1);

	/* Exit label */
	C_df_ilb(l2);
	C_asp(int_size);
}

void WithStat(struct node *nd)
{
	struct withdesig *wds;
	struct desig ds;
	struct scopelist *scl;

	if (nd->nd_type->tp_fund != T_RECORD)
	{
		node_error(nd, "record variable expected");
		return;
	}

	MarkDef(nd, (unsigned short) (D_USED | D_SET | D_WITH), 1);
	/*
	 if( (nd->nd_class == Arrow) &&
	 (nd->nd_right->nd_type->tp_fund & T_FILE) ) {
	 nd->nd_right->nd_def->df_flags |= D_WITH;
	 }
	 */

	scl = new_scopelist();
	scl->sc_scope = nd->nd_type->rec_scope;
	scl->next = CurrVis;
	CurrVis = scl;

	if (err_occurred)
		return;

	/* Generate code */

	CodeDAddress(nd);

	wds = new_withdesig();
	wds->w_next = WithDesigs;
	WithDesigs = wds;
	wds->w_scope = scl->sc_scope;

	/* create a desig structure for the temporary */
	ds.dsg_kind = DSG_FIXED;
	ds.dsg_offset = NewPtr(1);
	ds.dsg_name = 0;

	/* need some pointertype to store pointer */
	CodeStore(&ds, nil_type);

	/* record is indirectly available */
	ds.dsg_kind = DSG_PFIXED;
	wds->w_desig = ds;
}

void EndWith(struct scopelist *saved_scl, struct node *nd)
{
	/* restore scope, and release structures */
	struct scopelist *scl;
	struct withdesig *wds;
	struct node *nd1;

	while (CurrVis != saved_scl)
	{

		/* release scopelist */
		scl = CurrVis;
		CurrVis = CurrVis->next;
		free_scopelist(scl);

		if (WithDesigs == 0)
			continue; /* we didn't generate any code */

		/* release temporary */
		FreePtr(WithDesigs->w_desig.dsg_offset);

		/* release withdesig */
		wds = WithDesigs;
		WithDesigs = WithDesigs->w_next;
		free_withdesig(wds);
	}

	for (nd1 = nd; nd1 != NULLNODE; nd1 = nd1->nd_right)
	{
		MarkDef(nd1->nd_left, (unsigned short) (D_WITH), 0);
	}

	FreeNode(nd);
}
