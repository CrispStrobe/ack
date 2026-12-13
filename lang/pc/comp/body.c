#include    "parameters.h"
#include	"debug.h"

#include	<alloc.h>
#include	<assert.h>
#include	<em.h>
#include	<stdio.h>
#include	<stdlib.h>
#include	<string.h>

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
#include	"oop.h"
#include	"lookup.h"
#include	"required.h"

extern arith sfr_base;	/* main.c: the 8051 SFR window (Turbo51) */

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
void ProcStat(struct node *nd);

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

/* Turbo51: Lo(V) := E and Hi(V) := E store a byte of the word V (its
 * low byte first, as the 8051 keeps words) */
static int T51ByteAssign(struct node *left, struct node *right)
{
	struct def *df;
	struct node *v;
	int req;

	if (options['s'] || !sfr_base || left->nd_class != Call || !left->nd_left
	    || left->nd_left->nd_class != Name || !left->nd_right
	    || left->nd_right->nd_right)
		return 0;
	df = lookfor(left->nd_left, CurrVis, 0);
	if (!df || df->df_type != std_type
	    || ((req = df->df_value.df_reqname) != R_LO && req != R_HI))
		return 0;
	v = left->nd_right->nd_left;
	if (ChkLhs(v) & ChkExpression(right))
	{
		struct type *vt = BaseType(v->nd_type);

		if (!(vt->tp_fund & (T_INTEGER | T_POINTER)) || vt->tp_size != word_size)
			node_error(v, "\"%s\" := : a word variable expected",
				req == R_LO ? "lo" : "hi");
		else if (!(BaseType(right->nd_type)->tp_fund & (T_INTEGER | T_CHAR | T_ENUMERATION))
		    || BaseType(right->nd_type)->tp_size > word_size)
			node_error(right, "a byte value expected");
		else if (!err_occurred)
		{
			CodePExpr(right);
			CodeDAddress(v);
			if (req == R_HI)
				C_adp((arith) 1);
			C_sti((arith) 1);
		}
	}
	FreeNode(left);
	FreeNode(right);
	return 1;
}

void AssignStat(struct node *left, struct node *right)
{
	if (T51ByteAssign(left, right))
		return;
	if (CompoundOp)
	{
		int op = CompoundOp;

		CompoundOp = 0;
		CompoundStat(left, right, op);
		return;
	}

	if (!options['s'] && tstringlist_type && ChkTslAssign(left, right))
		return;

	if (!options['s'] && (left->nd_class == Name || left->nd_class == Link)
	    && oop_is_property_name(left->nd_IDF))
	{
		/* obj.Prop := v: a property with a write method is a call */
		int r;
		if (!ChkPropertyTarget(left))
		{
			FreeNode(left);
			FreeNode(right);
			return;
		}
		if ((left->nd_class == Def || left->nd_class == LinkDef)
		    && left->nd_def->df_kind == D_PROPERTY)
		{
			r = oop_property_assign(left, right);
			if (r == 2)
			{
				ProcStat(left);
				if (!err_occurred)
				{
					CodeCall(left);
					if (left->nd_type)
						C_asp(left->nd_type->tp_size < word_size
							? word_size : left->nd_type->tp_size);
				}
				FreeNode(left);
				return;
			}
			if (!r)
			{
				FreeNode(left);
				FreeNode(right);
				return;
			}
		}
	}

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
	right = SetFit(right, ltp);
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
		else if (left->nd_class == Def && left->nd_def
			 && left->nd_def->df_kind == D_VARIABLE
			 && left->nd_def->var_abs == VA_ABSBIT
			 && right->nd_class == Value)
		{
			/* Turbo51 bit := constant: one or/and of the byte, which
			 * mach/i51 turns into SETB/CLR for an SFR bit */
			struct def *bdf = left->nd_def;

			BitRMW(bdf->var_absaddr, (arith) 1 << bdf->var_bit,
				right->nd_INT != 0);
		}
		else if (left->nd_class == Def && left->nd_def
			 && left->nd_def->df_kind == D_VARIABLE
			 && left->nd_def->var_abs == VA_ABSBIT
			 && right->nd_class == Uoper && right->nd_symb == NOT
			 && right->nd_right->nd_class == Def
			 && right->nd_right->nd_def == left->nd_def)
		{
			/* bit := not bit: CPL */
			struct def *bdf = left->nd_def;

			BitRMW(bdf->var_absaddr, (arith) 1 << bdf->var_bit, 2);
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

/* Turbo Pascal: New(p, Init(...)) is new(p) followed by p^.Init(...),
 * Dispose(p, Done) is p^.Done followed by dispose(p).  The first of the
 * two is compiled here; nd becomes the second. */
static void OopNewDispose(struct node *nd)
{
	struct node *left = nd->nd_left;
	struct node *a2, *m, *margs = NULLNODE, *ar, *sel, *mc, *n1;
	int isnew;

	if (left->nd_class != Name || !nd->nd_right || !nd->nd_right->nd_right
	    || nd->nd_right->nd_right->nd_right)
		return;
	isnew = !strcmp(left->nd_IDF->id_text, "new");
	if (!isnew && strcmp(left->nd_IDF->id_text, "dispose"))
		return;
	a2 = nd->nd_right->nd_right->nd_left;
	if ((a2->nd_class == Call || a2->nd_class == NameOrCall)
	    && a2->nd_left && a2->nd_left->nd_class == Name)
	{
		m = a2->nd_left;
		margs = a2->nd_right;
	}
	else if (a2->nd_class == Name)
		m = a2;
	else
		return;
	if (!oop_is_method_name(m->nd_IDF))
		return;

	/* p^.m(args) */
	ar = MkNode(Arrow, NULLNODE, CopyNode(nd->nd_right->nd_left), &m->nd_token);
	ar->nd_symb = '^';
	sel = MkNode(Link, ar, NULLNODE, &m->nd_token);
	sel->nd_symb = '.';
	sel->nd_IDF = m->nd_IDF;
	mc = MkNode(Call, sel, margs, &m->nd_token);
	mc->nd_symb = '(';
	if (a2 != m)
		a2->nd_right = NULLNODE;
	FreeNode(nd->nd_right->nd_right);
	nd->nd_right->nd_right = NULLNODE;

	if (isnew)
	{
		n1 = MkNode(Call, left, nd->nd_right, &nd->nd_token);
		n1->nd_symb = '(';
		if (ChkCall(n1) && !err_occurred)
			CodeCall(n1);
		FreeNode(n1);
		*nd = *mc;
		free_node(mc);
	}
	else
	{
		if (ChkCall(mc) && !err_occurred)
			CodeCall(mc);
		FreeNode(mc);
	}
}

void ProcStat(struct node *nd)
{
	if (!options['s'] && nd->nd_class == Call)
		OopNewDispose(nd);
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

	/* Turbo51 (as Turbo Pascal) takes a global as well */
	if (df->df_scope != BlockScope
	    && !(sfr_base && !options['s'] && df->df_scope == GlobalScope))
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

	if (df->df_type == long_type && options['s'])
		node_error(nd, "for loop: control variable can not be a long");

	if (df->df_flags & D_INLOOP)
		node_error(nd, "for loop: control variable already used");

	if (df->df_flags & D_CONSTPAR)
		node_error(nd, "for loop: control variable is a const parameter");

	if ((df->df_flags & D_SETINHIGH) && df->df_scope == BlockScope)
		node_error(nd, "for loop: control variable already set in block");

	MarkDef(nd, (unsigned short) (D_LOOPVAR | D_INLOOP | D_SET | D_USED), 1);

	return;
}

void EndForStat(struct node *nd)
{
	struct def *df;

	if (nd->nd_class != Def || !(df = nd->nd_def) || df->df_kind != D_VARIABLE)
		return;

	if ((df->df_scope != BlockScope
			&& !(sfr_base && !options['s'] && df->df_scope == GlobalScope))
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

/* Turbo Pascal: a LongInt control variable where LongInt is wider than
 * Integer (the 16-bit targets) */
static int ForLong(struct node *nd)
{
	return long_type && long_size > int_size
		&& BaseType(nd->nd_type) == long_type;
}

static void ForWiden(struct node *nd)
{
	if (BaseType(nd->nd_type) != long_type)
		Int2Long();
}

/* The start of a for loop: initial and final value, the first test, the
 * body's label and the store of the control variable. The temporary of
 * the final value (or 0) is returned for CodeEndFor and FreeForTmp. */
arith CodeForStart(struct node *nd, int stepsize, label l1, label l2)
{
	arith tmp = 0;

	if (!ForLong(nd))
	{
		CodePExpr(nd->nd_left);
		C_dup(int_size);
		tmp = CodeInitFor(nd->nd_right, 2);
		CodeFor(nd, stepsize, l1, l2);
		return tmp;
	}
	CodePExpr(nd->nd_left);
	ForWiden(nd->nd_left);
	C_dup(long_size);
	CodePExpr(nd->nd_right);
	ForWiden(nd->nd_right);
	if (nd->nd_right->nd_class != Value)
	{
		tmp = TmpSpace(long_size, long_align);
		C_dup(long_size);
		C_sdl(tmp);
	}
	C_cmi(long_size);
	if (stepsize == 1)
		C_zgt(l2);
	else
		C_zlt(l2);
	C_df_ilb(l1);
	CodeDStore(nd);
	return tmp;
}

void FreeForTmp(struct node *nd, arith tmp)
{
	/* a long temporary is not reused (TmpSpace) */
	if (tmp && !ForLong(nd))
		FreeInt(tmp);
}

void CodeEndFor(struct node *nd, int stepsize, label l1, label l2, arith tmp2)
{
	if (ForLong(nd))
	{
		CodePExpr(nd);
		C_dup(long_size);
		if (tmp2)
			C_ldl(tmp2);
		else
		{
			CodePExpr(nd->nd_right);
			ForWiden(nd->nd_right);
		}
		C_cmi(long_size);
		C_zeq(l2);
		C_ldc((arith) 1);
		if (stepsize == 1)
			C_adi(long_size);
		else
			C_sbi(long_size);
		C_bra(l1);
		C_df_ilb(l2);
		C_asp(long_size);
		return;
	}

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

	if (!options['s'] && nd->nd_type->tp_fund == T_POINTER && oop_info(nd->nd_type))
	{
		/* with on a class instance */
		struct node *ar = MkNode(Arrow, NULLNODE, nd, &nd->nd_token);
		struct node tmp;
		ar->nd_symb = '^';
		ar->nd_type = PointedtoType(nd->nd_type);
		/* keep the caller's node: swap contents */
		tmp = *nd;
		*nd = *ar;
		*ar = tmp;
		nd->nd_right = ar;
	}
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
	wds->w_node = nd;
	wds->w_level = proclevel;

	/* create a desig structure for the temporary */
	ds = InitDesig;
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
