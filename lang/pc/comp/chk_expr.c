/* E X P R E S S I O N   C H E C K I N G */

/*	Check expressions, and try to evaluate them as far as possible.
 */

#include    "parameters.h"
#include	"debug.h"

#include    <stdlib.h>
#include    <stdio.h>
#include    <string.h>
#include	<alloc.h>
#include	<assert.h>
#include	<em_arith.h>
#include	<em_label.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"chk_expr.h"
#include	"const.h"
#include	"def.h"
#include	"idf.h"
#include	"main.h"
#include	"misc.h"
#include	"node.h"
#include	"required.h"
#include	"scope.h"
#include	"type.h"
#include	"typequiv.h"
#include	"readwrite.h"
#include	"body.h"
#include	"cstoper.h"
#include	"error.h"
#include	"lookup.h"
#include	"code.h"
#include	"oop.h"

extern arith sfr_base;	/* (main.c: Turbo51's targets) */


/* ChkCall is checking the routine part of a call: a method found there
 * is not turned into a call of its own (oop.c). */
static int in_call_head;

#ifdef DEBUG
static int ChkValue(struct node *);
#endif
static int ChkUnOper(struct node *);
static int ChkExCall(struct node *);
static int ChkStandard(struct node *, struct node *);
static int ChkProcCall(struct node *);
static int ChkTypeMethodCall(struct node *, struct def *);


static void Xerror(struct node *nd, char *mess)
{
	if (nd->nd_class == Def && nd->nd_def)
	{
		if (nd->nd_def->df_kind != D_ERROR)
			node_error(nd, "\"%s\": %s", nd->nd_def->df_idf->id_text, mess);
	}
	else
		node_error(nd, "%s", mess);
}

struct node *ZeroParam(void)
{
	struct node *nd;

	nd = MkLeaf(Value, &dot);
	nd->nd_type = int_type;
	nd->nd_symb = INTEGER;
	nd->nd_INT = (arith) 0;
	nd = MkNode(Link, nd, NULLNODE, &dot);
	nd->nd_symb = ',';

	return nd;
}

void MarkUsed(struct node *nd)
{
	while (nd && nd->nd_class != Def)
	{
		if ((nd->nd_class == Arrsel) || (nd->nd_class == LinkDef))
			nd = nd->nd_left;
		else if (nd->nd_class == Arrow || nd->nd_class == Cast)
			nd = nd->nd_right;
		else
			break;
	}

	if (nd && nd->nd_class == Def)
	{
		struct def *df = nd->nd_def;

		if (df->df_kind != D_FIELD)
		{
			if (!(df->df_flags & (D_SET | D_VARPAR))
					&& (df->df_scope == CurrentScope))
				if (!is_anon_idf(df->df_idf))
				{
					warning("\"%s\" used before set", df->df_idf->id_text);
				}
			df->df_flags |= (D_USED | D_SET);
		}
	}
}

int ChkConstant(struct node *expp)
{
	struct node *nd;

	if (!(nd = expp->nd_right))
		nd = expp;

	if (nd->nd_class == Name && !ChkLinkOrName(nd))
		return 0;

	if (nd->nd_class != Value || expp->nd_left)
	{
		Xerror(nd, "constant expected");
		return 0;
	}

	if (expp->nd_class == Uoper)
		return ChkUnOper(expp);
	else if (nd != expp)
	{
		Xerror(expp, "constant expected");
		return 0;
	}
	return 1;
}

int ChkVariable(struct node *expp)
{
	/* Check that "expp" indicates an item that can be accessed */

	if (!ChkLhs(expp))
		return 0;

	if (expp->nd_class == Def && expp->nd_def->df_kind == D_FUNCTION)
	{
		if (!options['s'] && expp->nd_def == CurrentFuncDef
		    && expp->nd_def->prc_res && CurrentResultDef)
		{
			expp->nd_def = CurrentResultDef;
			expp->nd_type = CurrentResultDef->df_type;
			return 1;
		}
		Xerror(expp, "illegal use of function name");
		return 0;
	}
	return 1;
}

int ChkLhs(struct node *expp)
{
	int class;


	if (!ChkVarAccess(expp)) return 0;

	class = expp->nd_class;

	/* a constant is replaced by it's value in ChkLinkOrName, check here !,
	 * the remaining classes are checked by ChkVarAccess
	 */
	if (class == Value)
	{
		node_error(expp, "can't access a value");
		return 0;
	}

	if (class == Def
			&& !(expp->nd_def->df_kind & (D_FIELD | D_FUNCTION | D_VARIABLE)))
	{
		Xerror(expp, "variable expected");
		return 0;
	}

	/* assignment to function name */
	if (class == Def && expp->nd_def->df_kind == D_FUNCTION)
	{
		if (expp->nd_def->prc_res)
			expp->nd_type = ResultType(expp->nd_def->df_type);
		else
		{
			Xerror(expp, "illegal assignment to function-name");
			return 0;
		}
	}

	return 1;
}

#ifdef DEBUG
static int ChkValue(struct node *expp)
{
	switch( expp->nd_symb )
	{
		case INTEGER:
		case REAL:
		case STRING:
		case NIL:
		return 1;

		default:
		crash("(ChkValue)");
	}
	UNREACHABLE_CODE;
}
#endif

int IsPcharType(struct type *tp)
{
	return tp->tp_fund == T_POINTER && PointedtoType(tp) == char_type;
}

/* FPC: a string, character string or character converts implicitly to
 * PChar (a NUL-terminated copy on the heap), and a PChar to a string.
 * Returns "nd" or a Cast node around it.
 */

static arith SetConstSize(struct node *nd);
static struct type *SetConstShrink(struct node *nd, arith sz);

struct node *PcharConvert(struct node *nd, struct type *target)
{
	struct type *st, *bt;
	struct node *cv;
	int kind = 0;

	if (options['s'] || !nd || !nd->nd_type || !target)
		return nd;
	st = BaseType(nd->nd_type);
	bt = BaseType(target);
	if (IsPcharType(bt) && (IsTurboString(st) || st->tp_fund == T_STRINGCONST
	    || st->tp_fund == T_CHAR))
		kind = 'P';
	else if (IsTurboString(bt) && IsPcharType(st))
		kind = 'S';
	if (!kind)
		return nd;
	cv = MkNode(Cast, NULLNODE, nd, &dot);
	cv->nd_symb = kind;
	cv->nd_type = kind == 'P' ? target : turbo_string255_type;
	return cv;
}

static int is_builtin_unit_id(const char *name)
{
	return IsUnitQualifier(name);
}

static struct def *mk_std_method_def(int req, int is_func)
{
	static struct def defs[256];
	struct def *d = &defs[req & 255];
	d->df_kind = is_func ? D_FUNCTION : D_PROCEDURE;
	d->df_type = std_type;
	d->df_value.df_reqname = req;
	d->df_flags = D_SET;
	if (!d->df_idf)
		d->df_idf = str2idf("method", 1);
	return d;
}

static int tsl_method_req(const char *m, int *is_func)
{
	*is_func = 0;
	if (!strcmp(m, "free") || !strcmp(m, "destroy")) return R_TSL_FREE;
	if (!strcmp(m, "clear")) return R_TSL_CLEAR;
	if (!strcmp(m, "sort")) return R_TSL_SORT;
	if (!strcmp(m, "add") || !strcmp(m, "append")) { *is_func = 1; return R_TSL_ADD; }
	if (!strcmp(m, "delete")) return R_TSL_DELETE;
	if (!strcmp(m, "indexof")) { *is_func = 1; return R_TSL_INDEXOF; }
	if (!strcmp(m, "find")) { *is_func = 1; return R_TSL_FIND; }
	if (!strcmp(m, "loadfromfile")) return R_TSL_LOAD;
	if (!strcmp(m, "savetofile")) return R_TSL_SAVE;
	if (!strcmp(m, "adddelimitedtext")) return R_TSL_ADDDELIM;
	if (!strcmp(m, "addstrings")) return R_TSL_ADDSTRINGS;
	if (!strcmp(m, "customsort")) return R_TSL_CSORT;
	if (!strcmp(m, "tostringarray")) { *is_func = 1; return R_TSL_TOARR; }
	if (!strcmp(m, "insert")) return R_TSL_INSERT;
	if (!strcmp(m, "exchange")) return R_TSL_EXCH;
	return 0;
}

static int tlst_method_req(const char *m, int *is_func)
{
	*is_func = 0;
	if (!strcmp(m, "free") || !strcmp(m, "destroy")) return R_TLST_FREE;
	if (!strcmp(m, "clear")) return R_TLST_CLEAR;
	if (!strcmp(m, "add")) { *is_func = 1; return R_TLST_ADD; }
	if (!strcmp(m, "insert")) return R_TLST_INSERT;
	if (!strcmp(m, "delete")) return R_TLST_DELETE;
	if (!strcmp(m, "exchange")) return R_TLST_EXCH;
	if (!strcmp(m, "first")) { *is_func = 1; return R_TLST_FIRST; }
	if (!strcmp(m, "last")) { *is_func = 1; return R_TLST_LAST; }
	if (!strcmp(m, "indexof")) { *is_func = 1; return R_TLST_INDEXOF; }
	return 0;
}

static int is_type_root_var(struct node *nd, struct type *target_tp)
{
	if (!target_tp)
		return 0;
	while (nd)
	{
		if (nd->nd_class == Name)
		{
			struct scopelist *scl = CurrVis;
			struct def *df = 0;
			while (scl)
			{
				if ((df = lookup(nd->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (df && df->df_type == target_tp)
				return 1;
			if (df && df->df_type && df->df_type->tp_fund == T_ARRAY
			    && df->df_type->arr_elem == target_tp)
				return 1;
			return 0;
		}
		if (nd->nd_class == Arrsel || nd->nd_class == Link || nd->nd_class == LinkDef)
			nd = nd->nd_left;
		else
			return 0;
	}
	return 0;
}

static int is_tsl_root_var(struct node *nd)
{
	return is_type_root_var(nd, tstringlist_type);
}

static int is_tlst_root_var(struct node *nd)
{
	return is_type_root_var(nd, tlist_type);
}

int ChkTslAssign(struct node *left, struct node *right)
{
	int req = 0;
	struct node *obj = NULLNODE;
	struct node *idx = NULLNODE;

	if (left->nd_class == Link && left->nd_symb == '.' && left->nd_left)
	{
		const char *m = left->nd_IDF->id_text;
		if (!strcmp(m, "text")) req = R_TSL_SETTEXT;
		else if (!strcmp(m, "commatext")) req = R_TSL_SETCOMMA;
		else if (!strcmp(m, "delimitedtext")) req = R_TSL_SETDELIM;
		if (!req || !is_tsl_root_var(left->nd_left))
			return 0;
		obj = left->nd_left;
	}
	else if (left->nd_class == Arrsel && left->nd_left)
	{
		if (left->nd_left->nd_class == Link && left->nd_left->nd_symb == '.'
		    && !strcmp(left->nd_left->nd_IDF->id_text, "strings")
		    && is_tsl_root_var(left->nd_left->nd_left))
		{
			req = R_TSL_SET;
			obj = left->nd_left->nd_left;
			idx = left->nd_right;
		}
		else if (left->nd_left->nd_class == Link && left->nd_left->nd_symb == '.'
		         && !strcmp(left->nd_left->nd_IDF->id_text, "items")
		         && is_tlst_root_var(left->nd_left->nd_left))
		{
			req = R_TLST_SET;
			obj = left->nd_left->nd_left;
			idx = left->nd_right;
		}
		else if (is_tsl_root_var(left->nd_left) || is_tlst_root_var(left->nd_left))
		{
			/* Distinguish TStringList/TList[i] vs array of TStringList/TList[i] */
			if (left->nd_left->nd_class == Name)
			{
				struct scopelist *scl = CurrVis;
				struct def *df = 0;
				while (scl)
				{
					if ((df = lookup(left->nd_left->nd_IDF, scl->sc_scope, D_INUSE)))
						break;
					scl = nextvisible(scl);
				}
				if (!df || (df->df_type != tstringlist_type && df->df_type != tlist_type))
					return 0;
				req = (df->df_type == tstringlist_type) ? R_TSL_SET : R_TLST_SET;
			}
			else
				return 0;
			obj = left->nd_left;
			idx = left->nd_right;
		}
		else
			return 0;
	}
	else
		return 0;

	if (!ChkVariable(obj))
		return 1;
	if (obj->nd_type != tstringlist_type && obj->nd_type != tlist_type)
		return 0;
	MarkUsed(obj);

	{
		struct node *call, *fn, *args;
		fn = MkLeaf(Def, &left->nd_token);
		fn->nd_def = mk_std_method_def(req, 0);
		fn->nd_type = std_type;
		if (req == R_TSL_SET || req == R_TLST_SET)
		{
			args = MkNode(Link, obj,
				MkNode(Link, idx,
					MkNode(Link, right, NULLNODE, &right->nd_token),
					&idx->nd_token),
				&obj->nd_token);
			args->nd_symb = args->nd_right->nd_symb = args->nd_right->nd_right->nd_symb = ',';
			if (left->nd_left->nd_class == Link)
				free_node(left->nd_left);
		}
		else
		{
			args = MkNode(Link, obj,
				MkNode(Link, right, NULLNODE, &right->nd_token),
				&obj->nd_token);
			args->nd_symb = args->nd_right->nd_symb = ',';
		}
		free_node(left);
		call = MkNode(Call, fn, args, &fn->nd_token);
		call->nd_symb = '(';
		if (ChkStandard(call, fn) && !err_occurred)
			CodeCall(call);
		FreeNode(call);
	}
	return 1;
}

int ChkLinkOrName(struct node *expp)
{
	struct def *df;

	expp->nd_type = error_type;

	if (expp->nd_class == Name)
	{
		expp->nd_def = lookfor(expp, CurrVis, 1);
		expp->nd_class = Def;
		expp->nd_type = expp->nd_def->df_type;
		if (expp->nd_def->df_kind == D_METHOD)
		{
			/* inside a function method, its name is the result */
			if (CurrentFuncDef && expp->nd_def->usd_def == CurrentFuncDef
			    && !in_call_head)
			{
				expp->nd_def = CurrentFuncDef;
				expp->nd_type = CurrentFuncDef->df_type;
			}
			else if (!in_call_head)
			{
				oop_method_value(expp);
				return ChkCall(expp);
			}
		}
		else if (expp->nd_def->df_kind == D_PROPERTY && !in_call_head)
		{
			if (!oop_property_read(expp))
				return 0;
			if (expp->nd_class == Call)
				return ChkCall(expp);
		}
	}
	else if (expp->nd_class == Link)
	{
		/* a selection from a record (or built-in unit qualification) */
		struct node *left = expp->nd_left;

		assert(expp->nd_symb == '.');

		if (!options['s'] && left->nd_class == Name
		    && is_builtin_unit_id(left->nd_IDF->id_text))
		{
			/* Resolve System.X / SysUtils.X / Math.X unless shadowed
			 * by an in-scope variable or record.
			 */
			struct scopelist *scl = CurrVis;
			struct def *udf = 0;
			while (scl)
			{
				if ((udf = lookup(left->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (!udf)
			{
				struct idf *rhs = expp->nd_IDF;
				FreeNode(left);
				expp->nd_left = NULLNODE;
				expp->nd_class = Name;
				expp->nd_IDF = rhs;
				/* U.X reaches the unit's X even where the program
				 * declared its own X (nd_def shares nd_IDF's
				 * storage: look up first) */
				{
					struct def *hdf = HiddenImport(rhs);

					expp->nd_def = hdf ? hdf : lookfor(expp, CurrVis, 1);
				}
				expp->nd_class = Def;
				expp->nd_type = expp->nd_def->df_type;
				goto resolved_def;
			}
		}

		if (!options['s'] && left->nd_class == Name)
		{
			struct scopelist *scl = CurrVis;
			struct def *tdf = 0;
			while (scl)
			{
				if ((tdf = lookup(left->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE))
			    && oop_info(tdf->df_type) && !in_call_head)
			{
				/* TFoo.Create without parentheses */
				oop_method_value(expp);
				return ChkCall(expp);
			}
			if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE)))
			{
				/* TStringList.Create / TList.Create without parens */
				if (!strcmp(expp->nd_IDF->id_text, "create")
				    && (tdf->df_type == tstringlist_type || tdf->df_type == tlist_type))
				{
					int req = (tdf->df_type == tstringlist_type) ? R_TSL_CREATE : R_TLST_CREATE;
					struct node *fn = MkLeaf(Def, &expp->nd_token);
					fn->nd_def = mk_std_method_def(req, 1);
					fn->nd_type = std_type;
					FreeNode(left);
					expp->nd_class = Call;
					expp->nd_symb = '(';
					expp->nd_left = fn;
					expp->nd_right = ZeroParam();
					expp->nd_type = tdf->df_type;
					return 1;
				}
				/* FPC/Delphi scoped enum: TEnumType.Member */
				if (tdf->df_type && tdf->df_type->tp_fund == T_ENUMERATION)
				{
					struct def *ed;
					for (ed = tdf->df_type->enm_enums; ed; ed = ed->enm_next)
					{
						if (ed->df_idf == expp->nd_IDF)
						{
							FreeNode(left);
							expp->nd_class = Value;
							expp->nd_symb = INTEGER;
							expp->nd_INT = (arith)ed->enm_val;
							expp->nd_left = expp->nd_right = NULLNODE;
							expp->nd_type = tdf->df_type;
							return 1;
						}
					}
				}
			}
		}

		if (!options['s'] && left->nd_class == Call)
		{
			if (!ChkExpression(left))
				return 0;
		}
		else if (!ChkVariable(left))
			return 0;

		if (!options['s'] && exception_type && left->nd_type == exception_type
		    && !strcmp(expp->nd_IDF->id_text, "classname"))
		{
			/* Exception.ClassName -> 'Exception' string constant */
			struct string *str = (struct string *)malloc(sizeof(struct string));
			str->s_length = 9;
			str->s_str = strdup("Exception");
			FreeNode(left);
			expp->nd_class = Value;
			expp->nd_symb = STRING;
			expp->nd_token.tk_data.tk_str = str;
			expp->nd_type = standard_type(T_STRINGCONST, 1, (arith)9);
			RomString(expp);
			expp->nd_left = expp->nd_right = NULLNODE;
			return 1;
		}

		if (!options['s'] && tstringlist_type && left->nd_type == tstringlist_type)
		{
			const char *m = expp->nd_IDF->id_text;
			int req = 0;
			struct type *rtp = turbo_string255_type;
			if (!strcmp(m, "text")) req = R_TSL_GETTEXT;
			else if (!strcmp(m, "commatext")) req = R_TSL_GETCOMMA;
			else if (!strcmp(m, "delimitedtext")) req = R_TSL_GETDELIM;
			else if (!strcmp(m, "tostringarray")) { req = R_TSL_TOARR; rtp = tstrarray_type; }
			if (req)
			{
				struct node *fn = MkLeaf(Def, &expp->nd_token);
				struct node *a = MkNode(Link, left, NULLNODE, &expp->nd_token);
				a->nd_symb = ',';
				fn->nd_def = mk_std_method_def(req, 1);
				fn->nd_type = std_type;
				expp->nd_class = Call;
				expp->nd_symb = '(';
				expp->nd_left = fn;
				expp->nd_right = a;
				expp->nd_type = rtp;
				return 1;
			}
		}

		if (!options['s'] && tlist_type && left->nd_type == tlist_type)
		{
			const char *m = expp->nd_IDF->id_text;
			int req = 0;
			if (!strcmp(m, "first")) req = R_TLST_FIRST;
			else if (!strcmp(m, "last")) req = R_TLST_LAST;
			if (req)
			{
				struct node *fn = MkLeaf(Def, &expp->nd_token);
				struct node *a = MkNode(Link, left, NULLNODE, &expp->nd_token);
				a->nd_symb = ',';
				fn->nd_def = mk_std_method_def(req, 1);
				fn->nd_type = std_type;
				expp->nd_class = Call;
				expp->nd_symb = '(';
				expp->nd_left = fn;
				expp->nd_right = a;
				expp->nd_type = gen_pointer_type;
				return 1;
			}
		}

		if (!options['s'] && IsTurboString(BaseType(left->nd_type))
		    && !strcmp(expp->nd_IDF->id_text, "capacity"))
		{
			/* ISO 10206 Extended Pascal: s.capacity */
			arith cap = TurboStringCap(BaseType(left->nd_type));
			FreeNode(left);
			expp->nd_class = Value;
			expp->nd_symb = INTEGER;
			expp->nd_INT = cap;
			expp->nd_left = expp->nd_right = NULLNODE;
			expp->nd_type = int_type;
			return 1;
		}

		if (!options['s'] && left->nd_type->tp_fund == T_POINTER
		    && PointedtoType(left->nd_type)->tp_fund == T_RECORD)
		{
			/* Delphi/FPC implicit pointer dereference: p.field -> p^.field */
			struct node *ar = MkNode(Arrow, NULLNODE, left, &expp->nd_token);
			ar->nd_symb = '^';
			ar->nd_type = PointedtoType(left->nd_type);
			expp->nd_left = left = ar;
		}

		if (left->nd_type->tp_fund != T_RECORD)
		{
			Xerror(left, "illegal selection");
			return 0;
		}

		if (!(df = lookup(expp->nd_IDF, left->nd_type->rec_scope, D_INUSE)))
		{
			id_not_declared(expp);
			return 0;
		}
		else
		{
			expp->nd_def = df;
			expp->nd_type = df->df_type;
			expp->nd_class = LinkDef;
			if (df->df_kind == D_METHOD && !in_call_head)
			{
				oop_method_value(expp);
				return ChkCall(expp);
			}
			if (df->df_kind == D_PROPERTY && !in_call_head)
			{
				if (!oop_property_read(expp))
					return 0;
				if (expp->nd_class == Call)
					return ChkCall(expp);
			}
		}
		return 1;
	}
resolved_def:
	assert(expp->nd_class == Def);

	df = expp->nd_def;

	if (df->df_kind & (D_ENUM | D_CONST))
	{
		MarkUsed(expp);
		/* Replace an enum-literal or a CONST identifier by its value.
		 */
		if (df->df_kind == D_ENUM)
		{
			expp->nd_class = Value;
			expp->nd_INT = df->enm_val;
			expp->nd_symb = INTEGER;
		}
		else
		{
			unsigned int ln = expp->nd_lineno;

			assert(df->df_kind == D_CONST);
			*expp = *(df->con_const);
			expp->nd_lineno = ln;
			if (expp->nd_class == Set && expp->nd_set)
			{
				size_t sz = (size_t) expp->nd_type->tp_size * (sizeof(arith) / (size_t) word_size);
				arith *cp = (arith *) malloc(sz);
				if (!cp) fatal("out of memory");
				memcpy(cp, expp->nd_set, sz);
				expp->nd_set = cp;
			}
		}
	}
	return df->df_kind != D_ERROR;
}

static int ChkExLinkOrName(struct node *expp)
{
	if (!ChkLinkOrName(expp))
		return 0;
	if (expp->nd_class != Def)
		return 1;

	if (!options['s'] && expp->nd_def->df_kind == D_FUNCTION
	    && expp->nd_def == CurrentFuncDef && expp->nd_def->prc_res
	    && CurrentResultDef)
	{
		expp->nd_def = CurrentResultDef;
		expp->nd_type = CurrentResultDef->df_type;
		return 1;
	}

	if (!options['s'] && expp->nd_def->df_type == std_type
	    && expp->nd_def->df_kind == D_FUNCTION)
	{
		struct def *df = expp->nd_def;
		struct node *fn = MkLeaf(Name, &expp->nd_token);
		fn->nd_IDF = df->df_idf;
		expp->nd_class = Call;
		expp->nd_symb = '(';
		expp->nd_left = fn;
		expp->nd_right = NULLNODE;
		return ChkExCall(expp);
	}

	if (!(expp->nd_def->df_kind & D_VALUE))
	{
		Xerror(expp, "value expected");
	}

	return 1;
}

static int ChkUnOper(struct node *expp)
{
	/*	Check an unary operation.
	 */
	struct node *right = expp->nd_right;
	struct type *tpr;

	if (expp->nd_symb == '^')
	{
		/* Turbo/FPC @variable or @routine address-of operator (lexed as '^'). */
		if (!options['s'] && right->nd_class == Name)
		{
			struct scopelist *scl = CurrVis;
			struct def *rdf = 0;
			while (scl)
			{
				if ((rdf = lookup(right->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (rdf && (rdf->df_kind & D_ROUTINE))
			{
				right->nd_def = rdf;
				right->nd_class = Def;
				right->nd_type = rdf->df_type;
				expp->nd_class = NameOrCall;
				expp->nd_left = right;
				expp->nd_right = NULLNODE;
				expp->nd_type = rdf->df_type;
				MarkUsed(right);
				return 1;
			}
		}
		if (!ChkVariable(right))
		{
			expp->nd_type = error_type;
			return 0;
		}
		MarkUsed(right);
		expp->nd_type = gen_pointer_type ? gen_pointer_type : nil_type;
		return 1;
	}

	if (!ChkExpression(right))
	{
		if (!expp->nd_type)
			expp->nd_type = error_type;
		return 0;
	}

	MarkUsed(right);

	if (!right->nd_type)
		right->nd_type = error_type;
	expp->nd_type = tpr = BaseType(right->nd_type);

	switch (expp->nd_symb)
	{
	case '+':
		if (tpr->tp_fund & T_NUMERIC)
		{
			*expp = *right;
			free_node(right);
			return 1;
		}
		break;

	case '-':
		if (tpr->tp_fund == T_INTEGER || tpr->tp_fund == T_LONG)
		{
			if (right->nd_class == Value)
				cstunary(expp);
			return 1;
		}
		if (tpr->tp_fund == T_REAL)
		{
			if (right->nd_class == Value)
			{
				expp->nd_token.tk_data.tk_real = right->nd_RIV;
				expp->nd_class = Value;
				expp->nd_symb = REAL;
				FreeNode(right);
				expp->nd_right = NULLNODE;
			}
			return 1;
		}
		break;

	case NOT:
		if (tpr == bool_type || (!options['s'] && (tpr->tp_fund & (T_INTEGER | T_LONG))))
		{
			if (right->nd_class == Value)
				cstunary(expp);
			return 1;
		}
		break;

	case '(':
		/* Delete the brackets */
		*expp = *right;
		free_node(right);
		return 1;

	default:
		crash("(ChkUnOper)");
	}
	node_error(expp, "\"%s\": illegal operand", symbol2str(expp->nd_symb));
	return 0;
}

static struct type *
ResultOfOperation(int operator, struct type *tpl, struct type *tpr)
{
	/* Return the result type of the binary operation "operator",
	 with operand types "tpl" and "tpr".
	 */

	switch (operator)
	{
	case '=':
	case NOTEQUAL:
	case '<':
	case '>':
	case LESSEQUAL:
	case GREATEREQUAL:
	case IN:
		return bool_type;
	case '+':
	case '-':
	case '*':
	case POWOP:
		if (tpl == real_type || tpr == real_type)
			return real_type;
		if (tpl == long_type || tpr == long_type)
			return long_type;
		return tpl;
	case '/':
		return real_type;
	case SHL:
	case SHR:
		return tpl;
	}
	if (tpr == long_type && tpl == int_type)
		return tpr;
	return tpl;
}

static int AllowedTypes(int operator)
{
	/* Return a bit mask indicating the allowed operand types for
	 binary operator "operator".
	 */

	switch (operator)
	{
	case '+':
	case '-':
	case '*':
		return T_NUMERIC | T_SET;
	case SYMDIFF:
		return T_SET;
	case '/':
	case POWOP:
		return T_NUMERIC;
	case DIV:
	case MOD:
	case SHL:
	case SHR:
		return T_INTEGER | T_LONG;
	case OR:
	case AND:
	case XOR:
		return options['s'] ? T_ENUMERATION
				    : (T_ENUMERATION | T_INTEGER | T_LONG);
	case '=':
	case NOTEQUAL:
		return T_ENUMERATION | T_CHAR | T_NUMERIC | T_SET | T_POINTER
				| T_STRINGCONST | T_STRING
				| (options['s'] ? 0 : T_ROUTINE);
	case LESSEQUAL:
	case GREATEREQUAL:
		return T_ENUMERATION | T_CHAR | T_NUMERIC | T_SET | T_STRINGCONST
				| (options['s'] ? 0 : T_POINTER);
	case '<':
	case '>':
		return T_ENUMERATION | T_CHAR | T_NUMERIC | T_STRINGCONST
				| (options['s'] ? 0 : T_POINTER);
	default:
		crash("(AllowedTypes)");
	}
	UNREACHABLE_CODE;
}

static int Boolean(int operator)
{
	return operator == OR || operator == AND || operator == XOR;
}

/* Types that can take part in a Turbo Pascal string operation: a string
 * variable, a character string, or a single character (one-character
 * string literals have type char).
 */
static int StrOperandType(struct type *tp)
{
	return IsTurboString(tp) || tp->tp_fund == T_STRINGCONST
		|| tp->tp_fund == T_CHAR || IsCharArray(tp);
}

static int ChkBinOper(struct node *expp)
{
	/*	Check a binary operation.
	 */
	struct node *left, *right;
	struct type *tpl, *tpr;
	int retval, allowed;

	left = expp->nd_left;
	right = expp->nd_right;

	if (!options['s'] && (expp->nd_symb == '=' || expp->nd_symb == NOTEQUAL)
	    && ((left->nd_class == NameOrCall && (right->nd_symb == NIL || right->nd_class == NameOrCall))
	        || (right->nd_class == NameOrCall && (left->nd_symb == NIL || left->nd_class == NameOrCall))))
	{
		retval = 1;
		if (left->nd_class == NameOrCall)
		{
			if (ChkLinkOrName(left->nd_left))
			{
				left->nd_type = left->nd_left->nd_type;
				MarkUsed(left->nd_left);
			}
			else
				retval = 0;
		}
		else
			retval &= ChkExpression(left);
		if (right->nd_class == NameOrCall)
		{
			if (ChkLinkOrName(right->nd_left))
			{
				right->nd_type = right->nd_left->nd_type;
				MarkUsed(right->nd_left);
			}
			else
				retval = 0;
		}
		else
			retval &= ChkExpression(right);
	}
	else if (!options['s'] && expp->nd_symb == '+' && right->nd_class == Xset)
	{
		/* Dynamic array concatenation with literal: a + [x, y] or a += [x] */
		retval = ChkExpression(left);
		MarkUsed(left);
		if (retval && left->nd_type && IsDynArray(BaseType(left->nd_type)))
		{
			struct type *datp = BaseType(left->nd_type);
			struct type *etp = datp->arr_elem;
			struct node *p;
			int ok = 1;
			for (p = right->nd_right; p; p = p->nd_right)
			{
				struct node *el = p->nd_left;
				if (!ChkExpression(el))
					ok = 0;
				else
				{
					MarkUsed(el);
					if (!TstAssCompat(etp, el->nd_type))
					{
						node_error(el, "incompatible element in dynamic array literal");
						ok = 0;
					}
				}
			}
			right->nd_type = datp;
			expp->nd_type = datp;
			return ok;
		}
		retval &= ChkExpression(right);
	}
	else
	{
		retval = ChkExpression(left);
		retval &= ChkExpression(right);
	}

	MarkUsed(left);
	MarkUsed(right);

	if (!left->nd_type)
		left->nd_type = error_type;
	if (!right->nd_type)
		right->nd_type = error_type;

	tpl = BaseType(left->nd_type);
	tpr = BaseType(right->nd_type);

	if (!options['s'] && expp->nd_symb == '+'
	    && IsDynArray(tpl) && IsDynArray(tpr)
	    && TstTypeEquiv(tpl->arr_elem, tpr->arr_elem))
	{
		expp->nd_type = tpl;
		return retval;
	}

	expp->nd_type = ResultOfOperation(expp->nd_symb, tpl, tpr);

	/* Turbo Pascal strings: comparison and concatenation.  The operands
	 * may be string variables, character strings, or single characters;
	 * the result of a comparison is boolean and that of a concatenation
	 * is a string.
	 */
	if (!options['s'] && StrOperandType(tpl) && StrOperandType(tpr) &&
	    (IsTurboString(tpl) || IsTurboString(tpr) ||
	     IsCharArray(tpl) || IsCharArray(tpr) ||
	     tpl->tp_fund == T_STRINGCONST || tpr->tp_fund == T_STRINGCONST ||
	     expp->nd_symb == '+'))
	{
		if (!retval)
			return 0;
		if (StrOperandType(tpl) && StrOperandType(tpr))
		{
			switch (expp->nd_symb)
			{
			case '=':
			case NOTEQUAL:
			case '<':
			case '>':
			case LESSEQUAL:
			case GREATEREQUAL:
				expp->nd_type = bool_type;
				return 1;
			case '+':
				if (left->nd_class == Value && right->nd_class == Value
				    && (tpl->tp_fund == T_STRINGCONST || tpl->tp_fund == T_CHAR)
				    && (tpr->tp_fund == T_STRINGCONST || tpr->tp_fund == T_CHAR))
				{
					/* Fold constant string/char concatenation so it is valid
					 * in Turbo/FPC const expressions as well as runtime code.
					 */
					arith l1 = (tpl->tp_fund == T_CHAR) ? 1 : left->nd_SLE;
					arith l2 = (tpr->tp_fund == T_CHAR) ? 1 : right->nd_SLE;
					arith nlen = l1 + l2;
					char c1 = (tpl->tp_fund == T_CHAR) ? (char) left->nd_INT : 0;
					char c2 = (tpr->tp_fund == T_CHAR) ? (char) right->nd_INT : 0;
					char *buf = malloc((size_t)(nlen + 1));

					if (l1 > 0)
						memcpy(buf, tpl->tp_fund == T_CHAR ? &c1 : left->nd_STR, (size_t) l1);
					if (l2 > 0)
						memcpy(buf + l1, tpr->tp_fund == T_CHAR ? &c2 : right->nd_STR, (size_t) l2);
					buf[nlen] = '\0';

					FreeNode(left);
					FreeNode(right);
					expp->nd_left = expp->nd_right = NULLNODE;
					expp->nd_class = Value;
					expp->nd_symb = STRING;
					if (nlen == 1)
					{
						expp->nd_INT = (unsigned char) buf[0];
						expp->nd_type = char_type;
						free(buf);
					}
					else
					{
						struct string *s = malloc(sizeof(struct string));
						s->s_str = buf;
						s->s_length = nlen;
						expp->nd_token.tk_data.tk_str = s;
						expp->nd_type = standard_type(T_STRINGCONST, 1, nlen);
						RomString(expp);
					}
					return 1;
				}
				expp->nd_type = turbo_string255_type;
				return 1;
			default:
				break;
			}
		}
		node_error(expp, "\"%s\": illegal operand type(s)",
				symbol2str(expp->nd_symb));
		return 0;
	}

	/* Check that the application of the operator is allowed on the type
	 of the operands.
	 There are some needles and pins:
	 - Boolean operators are only allowed on boolean operands, but the
	 "allowed-mask" of "AllowedTypes" can only indicate an enumeration
	 type.
	 - The IN-operator has as right-hand-side operand a set.
	 - Strings and packed arrays can be equivalent.
	 - In some cases, integers must be converted to reals.
	 - If one of the operands is the empty set then the result doesn't
	 have to be the empty set.
	 */

	if (expp->nd_symb == IN)
	{
		if (tpr->tp_fund != T_SET)
		{
			node_error(expp, "\"IN\": right operand must be a set");
			return 0;
		}
		if (!(tpl->tp_fund & T_ORDINAL))
		{
			node_error(expp, "\"IN\": left operand must be an ordinal");
			return 0;
		}
		if (!TstAssCompat(tpl, ElementType(tpr) ))
		{
			node_error(expp, "\"IN\": incompatible types");
			return 0;
		}
		if (left->nd_class == Value && right->nd_class == Set)
			cstset(expp);
		return retval;
	}

	if (!retval)
		return 0;

	allowed = AllowedTypes(expp->nd_symb);

	if (!(tpr->tp_fund & allowed) || !(tpl->tp_fund & allowed))
	{
		arith ub;

		if (allowed & T_STRINGCONST && (ub = IsString(tpl)))
		{
			if (ub == IsString(tpr))
				return 1;
			else
			{
				node_error(expp, "\"%s\": incompatible types",
						symbol2str(expp->nd_symb));
				return 0;
			}
		}
		else if (allowed & T_STRING && tpl->tp_fund == T_STRING)
			return 1;

		node_error(expp, "\"%s\": illegal operand type(s)",
				symbol2str(expp->nd_symb));
		return 0;
	}

	if (Boolean(expp->nd_symb))
	{
		if (tpl == bool_type && tpr == bool_type)
			;
		else if (!options['s'] && (tpl->tp_fund & (T_INTEGER | T_LONG))
				&& (tpr->tp_fund & (T_INTEGER | T_LONG)))
			;
		else
		{
			node_error(expp, "\"%s\": illegal operand type(s)",
					symbol2str(expp->nd_symb));
			return 0;
		}
	}

	if (expp->nd_symb == SHL || expp->nd_symb == SHR)
	{
		/* EM slu/sru take a word-sized shift count on top of stack */
		if (tpr == long_type)
		{
			expp->nd_right = MkNode(IntReduc, NULLNODE, expp->nd_right, &dot);
			expp->nd_right->nd_type = tpr = int_type;
		}
		if (left->nd_class == Value && right->nd_class == Value)
			cstbin(expp);
		return 1;
	}

	if (allowed & T_NUMERIC)
	{
		if ((tpl == int_type || tpl == long_type)
				&& (tpr == real_type || expp->nd_symb == '/'))
		{
			expp->nd_left = MkNode(Cast, NULLNODE, expp->nd_left, &dot);
			expp->nd_left->nd_type = tpl = real_type;
		}
		if (tpl == real_type && (tpr == int_type || tpr == long_type))
		{
			expp->nd_right = MkNode(Cast, NULLNODE, expp->nd_right, &dot);
			expp->nd_right->nd_type = tpr = real_type;
		}
		/* an integer constant becomes a long constant (cstbin folds
		 * Value operands only); anything else is coerced */
		if (tpl == int_type && tpr == long_type)
		{
			if (left->nd_class == Value)
				left->nd_type = long_type;
			else
			{
				expp->nd_left = MkNode(IntCoerc, NULLNODE, expp->nd_left, &dot);
				expp->nd_left->nd_type = long_type;
			}
			tpl = long_type;
		}
		else if (tpl == long_type && tpr == int_type)
		{
			if (right->nd_class == Value)
				right->nd_type = long_type;
			else
			{
				expp->nd_right = MkNode(IntCoerc, NULLNODE, expp->nd_right, &dot);
				expp->nd_right->nd_type = long_type;
			}
			tpr = long_type;
		}
	}

	/* Operands must be compatible */
	if (!TstCompat(tpl, tpr))
	{
		node_error(expp, "\"%s\": incompatible types",
				symbol2str(expp->nd_symb));
		return 0;
	}

	if (tpl->tp_fund & T_SET)
	{
		if (tpl == emptyset_type)
			left->nd_type = tpr;
		else if (tpr == emptyset_type)
			right->nd_type = tpl;
		else if (tpl->tp_size != tpr->tp_size)
		{
			/* sets of two sizes (Turbo51): a constant set (a
			 * constructor is the full set, type.c set_full) as small
			 * as its elements let it, then both at the larger */
			arith need;

			if (tpl->tp_size > tpr->tp_size && (need = SetConstSize(left)))
			{
				if (need <= tpr->tp_size)
					left->nd_type = tpr;
				else
					SetConstShrink(left, need);
				if (expp->nd_type == tpl)
					expp->nd_type = left->nd_type;
				tpl = left->nd_type;
			}
			else if (tpr->tp_size > tpl->tp_size && (need = SetConstSize(right)))
			{
				if (need <= tpl->tp_size)
					right->nd_type = tpl;
				else
					SetConstShrink(right, need);
				if (expp->nd_type == tpr)
					expp->nd_type = right->nd_type;
				tpr = right->nd_type;
			}
		}
		if (tpl->tp_fund & T_SET && tpl != emptyset_type && tpr != emptyset_type
		    && tpl->tp_size != tpr->tp_size)
		{
			if (tpl->tp_size < tpr->tp_size)
			{
				expp->nd_left = left = SetFit(left, tpr);
				if (expp->nd_type == tpl)
					expp->nd_type = tpr;
				tpl = tpr;
			}
			else
			{
				expp->nd_right = right = SetFit(right, tpl);
				if (expp->nd_type == tpr)
					expp->nd_type = tpl;
				tpr = tpl;
			}
		}

		if (expp->nd_type == emptyset_type ||
		    ((expp->nd_type->tp_flags & T_SETCONST) &&
		     !(tpr->tp_flags & T_SETCONST) &&
		     (expp->nd_symb == '+' || expp->nd_symb == '-' ||
		      expp->nd_symb == '*')))
			expp->nd_type = tpr;
		if (left->nd_class == Set && right->nd_class == Set)
			cstset(expp);
	}
	else if (tpl->tp_fund != T_REAL && left->nd_class == Value
			&& right->nd_class == Value)
		cstbin(expp);
	else if (!options['s'] && tpl->tp_fund == T_REAL)
		cstrealbin(expp);

	return 1;
}

/* A set value nd where a set of type to is wanted, of another size
 * (Turbo51's set sizes, type.c set_type): a constant retyped (the bits
 * beyond the smaller size dropped), anything else converted (code.c,
 * Cast 'Z') */
/* the largest value element el of a set constructor can have, or -1
 * if it is not bounded or can be negative */
static arith SetElMax(struct node *el)
{
	arith lb, ub;

	if( el->nd_class == Link && el->nd_symb == UPTO )	{
		arith l = SetElMax(el->nd_left), r = SetElMax(el->nd_right);
		return l < 0 || r < 0 ? -1 : (l > r ? l : r);
	}
	if( el->nd_class == Value )
		return el->nd_INT;
	if( !el->nd_type || !bounded(el->nd_type) )
		return -1;
	getbounds(el->nd_type, &lb, &ub);
	return lb < 0 ? -1 : ub;
}

/* The bytes (whole words) a set constructor nd needs for its elements:
 * a folded one its elements' (Set), one with variable elements their
 * types' (Xset); 0 if those are not bounded (the full set it is) */
static arith SetConstSize(struct node *nd)
{
	arith i;

	if( nd->nd_class == Xset && T51Bytes() )	{
		arith max = 0, m, bits = word_size * 8;
		struct node *l;

		for( l = nd->nd_right; l; l = l->nd_right )	{
			if( (m = SetElMax(l->nd_left)) < 0 )
				return 0;
			if( m > max )
				max = m;
		}
		return (max / bits + 1) * word_size;
	}
	if( nd->nd_class != Set )
		return 0;
	if( !nd->nd_set )
		return word_size;
	for( i = nd->nd_type->tp_size / word_size; i > 1; i-- )
		if( nd->nd_set[i - 1] )
			break;
	return i * word_size;
}

/* a constant set nd retyped to sz bytes (its elements fit) */
static struct type *SetConstShrink(struct node *nd, arith sz)
{
	struct type *tp = nd->nd_type;

	if( tp->tp_size != sz )	{
		tp = construct_type(T_SET, ElementType(nd->nd_type));
		tp->tp_flags |= T_SETCONST;
		tp->tp_size = tp->tp_psize = sz;
		tp->tp_align = tp->tp_palign = word_align;
		nd->nd_type = tp;
	}
	return tp;
}

struct node *SetFit(struct node *nd, struct type *to)
{
	struct type *from = nd->nd_type;
	struct node *cv;

	if( !to || !from || to->tp_fund != T_SET || from->tp_fund != T_SET
	    || from == emptyset_type || to == emptyset_type
	    || from->tp_size == to->tp_size )
		return nd;
	if( nd->nd_class == Set && from->tp_size > to->tp_size )	{
		/* (an assignment or a value parameter: the elements beyond
		 * are dropped, as a conversion would) */
		nd->nd_type = to;
		return nd;
	}
	if( nd->nd_class == Xset && from->tp_size > to->tp_size )	{
		/* built at the size wanted, if its elements fit (a
		 * constructor is the full set, type.c set_full) */
		arith need = SetConstSize(nd);

		if( need && need <= to->tp_size )	{
			nd->nd_type = to;
			return nd;
		}
	}
	cv = MkNode(Cast, NULLNODE, nd, &dot);
	cv->nd_symb = 'Z';
	cv->nd_type = to;
	return cv;
}

static int ChkElement(struct node *expp, struct type **tp,
		arith **set, unsigned *cnt)
{
	/*	Check elements of a set. This routine may call itself
	 recursively. Also try to compute the set!
	 */
	struct node *left = expp->nd_left;
	struct node *right = expp->nd_right;
	int i;

	if (expp->nd_class == Link && expp->nd_symb == UPTO)
	{
		/* [ ... , expr1 .. expr2,  ... ]
		 First check expr1 and expr2, and try to compute them.
		 */
		if (!ChkElement(left, tp, set, cnt) || !ChkElement(right, tp, set, cnt))
			return 0;

		if (left->nd_class == Value && right->nd_class == Value && *set)
		{

			if (left->nd_INT > right->nd_INT)
			{
				/* Remove lower and upper bound of the range.
				 */
				*cnt -= 2;
				(*set)[left->nd_INT / wrd_bits] &= ~(arith)(1UL
						<< (left->nd_INT % wrd_bits));
				(*set)[right->nd_INT / wrd_bits] &= ~(arith)(1UL
						<< (right->nd_INT % wrd_bits));
			}
			else
				/* We have a constant range. Put all elements
				 in the set.
				 */
				for (i = left->nd_INT + 1; i < right->nd_INT; i++)
					(*set)[i / wrd_bits] |= (arith)(1UL << (i % wrd_bits));
		}
		return 1;
	}

	/* Here, a single element is checked
	 */
	if (!ChkExpression(expp)) return 0;
	MarkUsed(expp);

	if (expp->nd_type == error_type)
		return 0;

	if (*tp == emptyset_type)
	{
		/* first element in set determines the type of the set */
		unsigned size;

		set_full = 1;
		*tp = set_type(expp->nd_type, 0);
		set_full = 0;
		if (*tp == error_type)
			return 0;
		(*tp)->tp_flags |= T_SETCONST;
		size = (*tp)->tp_size * (sizeof(arith) / word_size);
		*set = (arith *) calloc(size, 1);
	}
	else if (!TstCompat(ElementType(*tp), expp->nd_type))
	{
		node_error(expp, "set element has incompatible type");
		return 0;
	}

	if (expp->nd_class == Value)
	{
		/* a constant element
		 */
		i = expp->nd_INT;

		if (expp->nd_type == int_type)
		{
			/* Check only integer base-types because they are not
			 equal to the integer host-type. The other base-types
			 are equal to their host-types.
			 */

			if (i < 0 || i > max_intset)
			{
				node_error(expp, "set element out of range");
				return 0;
			}
		}

		if (*set)
			(*set)[i / wrd_bits] |= (arith)(1UL << (i % wrd_bits));
		(*cnt)++;
	}
	else if (*set)
	{
		free((char *) *set);
		*set = (arith *) 0;
	}

	return 1;
}

static int ChkSet(struct node *expp)
{
	/*	Check the legality of a SET aggregate, and try to evaluate it
	 compile time. Unfortunately this is all rather complicated.
	 */
	struct node *nd = expp->nd_right;
	arith *set = (arith *) 0;
	unsigned cnt = 0;

	assert(expp->nd_symb == SET);

	expp->nd_type = emptyset_type;

	/* Now check the elements given, and try to compute a constant set.
	 First allocate room for the set, but only if it isn't empty.
	 */
	if (!nd)
	{
		/* The resulting set IS empty, so we just return
		 */
		expp->nd_class = Set;
		expp->nd_set = (arith *) 0;
		return 1;
	}

	/* Now check the elements, one by one
	 */
	while (nd)
	{
		assert(nd->nd_class == Link && nd->nd_symb == ',');

		if (!ChkElement(nd->nd_left, &(expp->nd_type), &set, &cnt))
			return 0;
		nd = nd->nd_right;
	}

	if (set)
	{
		/* Yes, it was a constant set, and we managed to compute it!
		 Notice that at the moment there is no such thing as
		 partial evaluation. Either we evaluate the set, or we
		 don't (at all). Improvement not neccesary (???)
		 ??? sets have a contant part and a variable part ???
		 */
		expp->nd_class = Set;
		if (!cnt)
		{
			/* after all the work we've done, the set turned out
			 out to be empty!
			 */
			free((char *) set);
			set = (arith *) 0;
		}
		expp->nd_set = set;
		FreeNode(expp->nd_right);
		expp->nd_right = NULLNODE;
	}

	return 1;
}

char *ChkAllowedVar(struct node *nd, int reading)
/* reading indicates read or readln */

{
	char *message = 0;

	switch (nd->nd_class)
	{
	case Def:
		if (nd->nd_def->df_flags & D_INLOOP)
		{
			message = "control variable";
			break;
		}
		if (nd->nd_def->df_flags & D_CONSTPAR)
		{
			message = "const parameter";
			break;
		}
		if (nd->nd_def->df_kind != D_FIELD)
			break;
		/* FALL THROUGH */

	case LinkDef:
		assert(nd->nd_def->df_kind == D_FIELD);

		if ((nd->nd_def->fld_flags & F_PACKED) && !T51Bytes())
			message = "field of packed record";
		else if (nd->nd_def->fld_flags & F_SELECTOR)
			message = "variant selector";
		break;

	case Arrsel:
		if (IsPacked(nd->nd_left->nd_type) && !T51Bytes())
			if (!reading && (options['s'] || !IsTurboString(BaseType(nd->nd_left->nd_type))))
				message = "component of packed array";
		break;

	case Cast:
		return ChkAllowedVar(nd->nd_right, reading);

	case Arrow:
		if (nd->nd_right->nd_type->tp_fund == T_FILE)
			message = "filebuffer variable";
		break;

	default:
		crash("(ChkAllowedVar)");
		UNREACHABLE_CODE;
	}
	MarkDef(nd, D_SET, 1);
	return message;
}

static int ChkVarPar(struct node *nd, struct node *name)
{
	/* 	ISO 6.6.3.3 :
	 An actual variable parameter shall not denote a field
	 that is the selector of a variant-part or a component
	 of a variable where that variable possesses a type
	 that is designated packed.
	 */
	static char err_mes[80];
	char *message = (char *) 0;

	if (!ChkVariable(nd))
		return 0;

	message = ChkAllowedVar(nd, 0);

	if (message)
	{
		sprintf(err_mes, "%s can't be a variable parameter", message);
		Xerror(name, err_mes);
		return 0;
	}
	return 1;
}

static struct node *
getarg(struct node **argp, int bases, int varaccess, struct node *name,
		struct type *paramtp)
{
	/*	This routine is used to fetch the next argument from an
	 argument list. The argument list is indicated by "argp".
	 The parameter "bases" is a bitset indicating which types are
	 allowed at this point, and "varaccess" is a flag indicating
	 that the address from this argument is taken, so that it
	 must be a varaccess and may not be a register variable.
	 */
	struct node *arg = (*argp)->nd_right;
	struct node *left;

	if (!arg)
	{
		Xerror(name, "too few arguments supplied");
		return 0;
	}

	left = arg->nd_left;
	*argp = arg;

	if (paramtp && paramtp->tp_fund & T_ROUTINE)
	{
		/* From the context it appears that the occurrence of the
		 procedure/function-identifier is not a call.
		 */
		if (left->nd_class == NameOrCall)
		{
			if (ChkLinkOrName(left->nd_left))
			{
				left->nd_type = left->nd_left->nd_type;
				MarkUsed(left->nd_left);
			}
			else
				return 0;
		}
		else if (!options['s'] && ChkExpression(left))
		{
			if (!(left->nd_type->tp_fund & T_ROUTINE) && left->nd_type != nil_type)
			{
				Xerror(name, "illegal proc/func parameter");
				return 0;
			}
		}
		else
		{
			Xerror(name, "illegal proc/func parameter");
			return 0;
		}
	}
	else if (!options['s'] && paramtp && IsDynArray(paramtp) && !varaccess
	         && left->nd_class == Xset)
	{
		/* FPC/Delphi open-array literal argument: foo([e1, e2, ...]) */
		struct node *p;
		struct type *etp = paramtp->arr_elem;

		for (p = left->nd_right; p; p = p->nd_right)
		{
			struct node *el = p->nd_left;
			if (el->nd_class == Link && el->nd_symb == UPTO)
			{
				node_error(el, "range not allowed in open array argument");
				return 0;
			}
			if (!ChkExpression(el))
				return 0;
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
				node_error(el, "type incompatibility in open array element");
				return 0;
			}
		}
		left->nd_type = paramtp;
		return left;
	}
	else if (varaccess == 2)
	{
		/* Standard procedures taking a file-variable (ISO 6.6.5.2)
		 * or pointer variable-access (new, ISO 6.6.5.3) are not
		 * subject to the user VAR-parameter packed-component ban.
		 */
		if (!ChkVariable(left))
		{
			MarkUsed(left);
			return 0;
		}
		MarkDef(left, D_SET, 1);
	}
	else if (varaccess)
	{
		if (!ChkVarPar(left, name))
		{
			MarkUsed(left);
			return 0;
		}
	}
	else if (!ChkExpression(left))
	{
		MarkUsed(left);
		return 0;
	}

	MarkUsed(left);

	if (!varaccess && bases == T_INTEGER
			&& BaseType(left->nd_type)->tp_fund == T_LONG)
	{
		arg->nd_left = MkNode(IntReduc, NULLNODE, left, &dot);
		arg->nd_left->nd_type = int_type;
		left = arg->nd_left;
	}

	if (bases && !(BaseType(left->nd_type)->tp_fund & bases))
	{
		Xerror(name, "unexpected parameter type");
		return 0;
	}

	return left;
}

static int ChkProcCall(struct node *expp)
{
	/*	Check a procedure call
	 */
	struct node *left;
	struct node *name;
	struct paramlist *param;
	char ebuf[80];
	int retval = 1;
	int cnt = 0;
	int new_par_section;
	struct type *lasttp = NULLTYPE;
	struct node *call = expp;	/* getarg() moves expp along the arguments */

	name = left = expp->nd_left;

	if (left->nd_type == error_type)
	{
		/* Just check parameters as if they were value parameters
		 */
		expp->nd_type = error_type;
		while (expp->nd_right)
			(void) getarg(&expp, 0, 0, name, NULLTYPE );
		return 0;
	}

	expp->nd_type = ResultType(left->nd_type);

	/* Check parameter list
	 */
	param = ParamList(left->nd_type);
	if (expp->nd_oop == OOP_NEW && param)
		param = param->next;	/* self is the new instance */
	for ( ; param; param = param->next)
	{
		if (!options['s'] && !expp->nd_right && param->par_def->var_init)
		{
			/* FPC/Delphi default parameter value */
			struct node *dv = param->par_def->var_init;
			struct node *cp = MkLeaf(dv->nd_class, &dv->nd_token);
			*cp = *dv;
			cp->nd_left = cp->nd_right = NULLNODE;
			expp->nd_right = MkNode(Link, cp, NULLNODE, &dot);
			expp->nd_right->nd_symb = ',';
		}
		if (!(left = getarg(&expp, 0, IsVarParam(param) ? 1 : 0, name,
				TypeOfParam(param))))
			return 0;

		cnt++;
		if (!IsVarParam(param))
		{
			expp->nd_left = PcharConvert(left, TypeOfParam(param));
			expp->nd_left = SetFit(expp->nd_left, TypeOfParam(param));
			left = expp->nd_left;
		}
		new_par_section = lasttp != TypeOfParam(param);
		if (!TstParCompat(TypeOfParam(param), left->nd_type,
				(int) IsVarParam(param), left, new_par_section))
		{
			sprintf(ebuf, "type incompatibility in parameter %d", cnt);
			Xerror(name, ebuf);
			retval = 0;
		}

		/* Convert between integers and longs.
		 */
		if (!IsVarParam(param) && options['d'])
		{
			if (left->nd_type->tp_fund == T_INTEGER
					&& TypeOfParam(param)->tp_fund == T_LONG)
			{
				expp->nd_left = MkNode(IntCoerc, NULLNODE, left, &dot);
				expp->nd_left->nd_type = long_type;
				left = expp->nd_left;
			}
			else if (left->nd_type->tp_fund == T_LONG
					&& TypeOfParam(param)->tp_fund == T_INTEGER)
			{
				expp->nd_left = MkNode(IntReduc, NULLNODE, left, &dot);
				expp->nd_left->nd_type = int_type;
				left = expp->nd_left;
			}
		}

		if (left->nd_type == emptyset_type)
			/* type of emptyset determined by the context */
			left->nd_type = TypeOfParam(param);

		lasttp = TypeOfParam(param);
	}

	if (expp->nd_right)
	{
		Xerror(name, "too many arguments supplied");
		while (expp->nd_right)
			(void) getarg(&expp, 0, 0, name, NULLTYPE );
		return 0;
	}

	if (call->nd_oop == OOP_NEW)
		call->nd_type = call->nd_otype;
	return retval;
}

/* T.M(...) with T an object or class type: TClass.Create allocates an
 * instance; a class method is called without self; otherwise (TParent.M
 * inside a method) self is passed and the call is static. */
/* The left side of an assignment that may be a property: check it
 * without reading the property. */
int ChkPropertyTarget(struct node *left)
{
	int r;

	in_call_head = 1;
	r = ChkLinkOrName(left);
	in_call_head = 0;
	return r;
}

static int ChkTypeMethodCall(struct node *expp, struct def *tdf)
{
	struct node *left = expp->nd_left;
	struct objinfo *oi = oop_info(tdf->df_type);
	struct def *md = lookup(left->nd_IDF, oi->oi_scope, D_INUSE);
	struct def *rdf;
	struct node *fn;

	if (!md || md->df_kind != D_METHOD)
	{
		node_error(left, "\"%s\" is not a method of \"%s\"",
			left->nd_IDF->id_text, tdf->df_idf->id_text);
		return 0;
	}
	rdf = md->usd_def;
	fn = MkLeaf(Def, &left->nd_token);
	fn->nd_def = rdf;
	fn->nd_type = rdf->df_type;
	FreeNode(left);
	expp->nd_left = fn;
	if (rdf->prc_mflags & M_CLASSM)
		return ChkProcCall(expp);
	if ((rdf->prc_mflags & M_CTOR) && oi->oi_kind == OBJ_CLASS)
	{
		expp->nd_oop = OOP_NEW;
		expp->nd_otype = oi->oi_self;
		return ChkProcCall(expp);
	}
	/* TParent.M(...) inside a method of a descendant */
	{
		struct node *a = MkLeaf(Name, &fn->nd_token);
		a->nd_IDF = str2idf("self", 0);
		a = MkNode(Link, a, expp->nd_right, &fn->nd_token);
		a->nd_symb = ',';
		expp->nd_right = a;
	}
	return ChkProcCall(expp);
}

int ChkCall(struct node *expp)
{
	/*	Check something that looks like a procedure or function call.
	 Of course this does not have to be a call at all,
	 it may also be a standard procedure call.
	 */

	/* First, get the name of the function or procedure
	 */
	struct node *left = expp->nd_left;

	expp->nd_type = error_type;

	if (!options['s'] && left->nd_class == Link && left->nd_symb == '.' && left->nd_left)
	{
		const char *m = left->nd_IDF->id_text;
		struct node *recv = left->nd_left;

		/* Strip built-in unit qualification on receiver: SysUtils.Exception.Create(...) */
		if (recv->nd_class == Link && recv->nd_symb == '.'
		    && recv->nd_left && recv->nd_left->nd_class == Name
		    && is_builtin_unit_id(recv->nd_left->nd_IDF->id_text))
		{
			struct scopelist *scl = CurrVis;
			struct def *udf = 0;
			while (scl)
			{
				if ((udf = lookup(recv->nd_left->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (!udf)
			{
				struct idf *rhs = recv->nd_IDF;
				FreeNode(recv->nd_left);
				recv->nd_left = NULLNODE;
				recv->nd_class = Name;
				recv->nd_IDF = rhs;
			}
		}

		if (recv->nd_class == Name)
		{
			struct scopelist *scl = CurrVis;
			struct def *tdf = 0;
			while (scl)
			{
				if ((tdf = lookup(recv->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE)) && oop_info(tdf->df_type))
				return ChkTypeMethodCall(expp, tdf);
			if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE)))
			{
				if ((!strcmp(m, "create") || (!strcmp(m, "createfmt") && tdf->df_type == exception_type))
				    && (tdf->df_type == exception_type || tdf->df_type == tstringlist_type || tdf->df_type == tlist_type))
				{
					int req = (tdf->df_type == exception_type) ? R_EXC_CREATE
						: (tdf->df_type == tstringlist_type ? R_TSL_CREATE : R_TLST_CREATE);
					struct node *fn = MkLeaf(Def, &left->nd_token);
					fn->nd_def = mk_std_method_def(req, 1);
					fn->nd_type = std_type;
					FreeNode(left);
					expp->nd_left = fn;
					return ChkStandard(expp, fn);
				}
				/* Delphi/FPC string helper: string.Join(sep, arr) */
				if (!strcmp(m, "join") && turbo_string255_type
				    && tdf->df_type == turbo_string255_type)
				{
					struct node *fn = MkLeaf(Def, &left->nd_token);
					fn->nd_def = mk_std_method_def(R_STR_JOIN, 1);
					fn->nd_type = std_type;
					FreeNode(left);
					expp->nd_left = fn;
					return ChkStandard(expp, fn);
				}
			}
		}
		if (tstringlist_type)
		{
			int is_fn = 0;
			int req = tsl_method_req(m, &is_fn);
			if (req && is_tsl_root_var(recv))
			{
				if (ChkVariable(recv) && recv->nd_type == tstringlist_type)
				{
					struct node *fn = MkLeaf(Def, &left->nd_token);
					struct node *a = MkNode(Link, recv, expp->nd_right, &left->nd_token);
					a->nd_symb = ',';
					fn->nd_def = mk_std_method_def(req, is_fn);
					fn->nd_type = std_type;
					free_node(left);
					expp->nd_left = fn;
					expp->nd_right = a;
					return ChkStandard(expp, fn);
				}
				return 0;
			}
		}
		if (tlist_type)
		{
			int is_fn = 0;
			int req = tlst_method_req(m, &is_fn);
			if (req && is_tlst_root_var(recv))
			{
				if (ChkVariable(recv) && recv->nd_type == tlist_type)
				{
					struct node *fn = MkLeaf(Def, &left->nd_token);
					struct node *a = MkNode(Link, recv, expp->nd_right, &left->nd_token);
					a->nd_symb = ',';
					fn->nd_def = mk_std_method_def(req, is_fn);
					fn->nd_type = std_type;
					free_node(left);
					expp->nd_left = fn;
					expp->nd_right = a;
					return ChkStandard(expp, fn);
				}
				return 0;
			}
		}
		/* Delphi/FPC string helper: s.Split(seps[, opts]) */
		if (!strcmp(m, "split") && turbo_string255_type)
		{
			if (ChkExpression(recv) && StrOperandType(BaseType(recv->nd_type)))
			{
				struct node *fn = MkLeaf(Def, &left->nd_token);
				struct node *a = MkNode(Link, recv, expp->nd_right, &left->nd_token);
				a->nd_symb = ',';
				fn->nd_def = mk_std_method_def(R_STR_SPLIT, 1);
				fn->nd_type = std_type;
				free_node(left);
				expp->nd_left = fn;
				expp->nd_right = a;
				return ChkStandard(expp, fn);
			}
		}
	}

	in_call_head = 1;
	if (left->nd_class == Def || left->nd_class == LinkDef)
		;	/* resolved already (a method call made in oop.c) */
	else if (!((left->nd_class == Arrsel || left->nd_class == Arrow)
	      ? ChkVariable(left)
	      : ChkLinkOrName(left)))
	{
		in_call_head = 0;
		return 0;
	}
	in_call_head = 0;
	if (oop_is_method_ref(left))
	{
		oop_call(expp, 0);
		return ChkProcCall(expp);
	}
	if ((left->nd_class == Def || left->nd_class == LinkDef)
	    && left->nd_def->df_kind == D_PROPERTY)
	{
		/* a property whose getter returns a routine or takes indices */
		if (!oop_property_read(left))
			return 0;
		if (left->nd_class == Call && !ChkCall(left))
			return 0;
	}

	{
		MarkUsed(left);
		if (IsProcCall(left) || left->nd_type == error_type)
		{
			/* A call.
			 It may also be a call to a standard procedure
			 */

			if (left->nd_type == std_type)
				/* A standard procedure
				 */
				return ChkStandard(expp, left);

			/* Here, we have found a real procedure call. 
			 */
		}
		else if (!options['s'] && left->nd_class == Def
		         && (left->nd_def->df_kind & (D_TYPE | D_FTYPE))
		         && expp->nd_right && !expp->nd_right->nd_right)
		{
			/* Turbo/FPC typecast: TypeId(expr) */
			struct type *dst = left->nd_def->df_type;
			struct type *bdst = BaseType(dst);
			struct node *link = expp->nd_right;
			struct node *argnd = link->nd_left;
			struct type *src, *bsrc;

			if (!ChkExpression(argnd))
				return 0;
			MarkUsed(argnd);
			src = argnd->nd_type;
			bsrc = BaseType(src);

			if (bdst == real_type && (bsrc->tp_fund & (T_INTEGER | T_LONG)))
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				expp->nd_class = Cast;
				expp->nd_left = NULLNODE;
				expp->nd_right = argnd;
				expp->nd_type = dst;
				return 1;
			}
			if (bdst == real_type && bsrc == real_type)
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				*expp = *argnd;
				expp->nd_type = dst;
				free_node(argnd);
				return 1;
			}
			if ((bdst->tp_fund & T_ORDINAL) && (bsrc->tp_fund & T_ORDINAL))
			{
				if (argnd->nd_class == Value)
				{
					arith v = argnd->nd_INT;
					FreeNode(left);
					FreeNode(link);
					expp->nd_class = Value;
					expp->nd_symb = (bdst == char_type) ? STRING : INTEGER;
					expp->nd_INT = v;
					expp->nd_left = expp->nd_right = NULLNODE;
					expp->nd_type = dst;
					return 1;
				}
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				if (bdst == long_type && bsrc != long_type)
					expp->nd_class = IntCoerc;
				else if (bdst != long_type && bsrc == long_type)
					expp->nd_class = IntReduc;
				else
				{
					expp->nd_class = Uoper;
					expp->nd_symb = '(';
				}
				expp->nd_left = NULLNODE;
				expp->nd_right = argnd;
				expp->nd_type = dst;
				return 1;
			}
			if (((bdst->tp_fund == T_POINTER || IsDynArray(bdst))
			     && (bsrc->tp_fund == T_POINTER || IsDynArray(bsrc)
			         || (bsrc->tp_fund & (T_INTEGER | T_LONG))))
			    || ((bdst->tp_fund & (T_INTEGER | T_LONG))
			        && (bsrc->tp_fund == T_POINTER || IsDynArray(bsrc))))
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				expp->nd_class = Uoper;
				expp->nd_symb = '(';
				expp->nd_left = NULLNODE;
				expp->nd_right = argnd;
				expp->nd_type = dst;
				return 1;
			}
			/* Turbo/FPC PChar(s) / PAnsiChar(s) / Pointer(s) on ShortString or string literal */
			if (bdst->tp_fund == T_POINTER
			    && (PointedtoType(bdst) == char_type || bdst == gen_pointer_type)
			    && (IsTurboString(bsrc) || bsrc->tp_fund == T_STRINGCONST))
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				expp->nd_class = Cast;
				expp->nd_symb = '(';
				expp->nd_left = NULLNODE;
				expp->nd_right = argnd;
				expp->nd_type = dst;
				return 1;
			}
			/* FPC/Delphi untyped pointer deref cast: integer(p^) -> PInteger(p)^ */
			if (argnd->nd_class == Arrow && argnd->nd_type == void_type
			    && dst != error_type && dst != void_type)
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				*expp = *argnd;
				expp->nd_type = dst;
				free_node(argnd);
				return 1;
			}
			/* FPC/Delphi variable typecast: TArray(v) or TRec(v) */
			if ((bdst->tp_fund & (T_ARRAY | T_RECORD | T_SET))
			    && (argnd->nd_class == Def || argnd->nd_class == Arrsel
			        || argnd->nd_class == LinkDef || argnd->nd_class == Arrow))
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				expp->nd_class = Cast;
				expp->nd_symb = '(';
				expp->nd_left = NULLNODE;
				expp->nd_right = argnd;
				expp->nd_type = dst;
				return 1;
			}
			/* Turbo51: Byte(S) / Word(S) of a set that is one word
			 * (its elements 0..15 are its bits) */
			if (!options['s'] && sfr_base && (bdst->tp_fund & (T_INTEGER | T_ENUMERATION | T_CHAR))
			    && bsrc->tp_fund == T_SET && bsrc->tp_size == word_size)
			{
				link->nd_left = NULLNODE;
				FreeNode(left);
				FreeNode(link);
				expp->nd_class = Uoper;
				expp->nd_symb = '(';
				expp->nd_left = NULLNODE;
				expp->nd_right = argnd;
				expp->nd_type = dst;
				return 1;
			}
			node_error(left, "illegal typecast");
			return 0;
		}
		else
		{
			node_error(left, "procedure or function expected");
			return 0;
		}
	}
	return ChkProcCall(expp);
}

static int ChkExCall(struct node *expp)
{
	if (!ChkCall(expp))
	{
		if (!expp->nd_type)
			expp->nd_type = error_type;
		return 0;
	}

	if (!expp->nd_type)
	{
		node_error(expp, "function call expected");
		expp->nd_type = error_type;
		return 0;
	}
	return 1;
}

static int ChkNameOrCall(struct node *expp)
{
	/* From the context it appears that the occurrence of the function-
	 identifier is a call to that function
	 */
	assert(expp->nd_class == NameOrCall);
	if (!options['s'] && expp->nd_left && expp->nd_left->nd_class == Name)
	{
		struct scopelist *scl = CurrVis;
		struct def *df = 0;
		while (scl)
		{
			if ((df = lookup(expp->nd_left->nd_IDF, scl->sc_scope, D_INUSE)))
				break;
			scl = nextvisible(scl);
		}
		if (df && df == CurrentFuncDef && df->prc_res
		    && ParamList(df->df_type) != 0)
		{
			/* Turbo/FPC: referencing a parameterized function's own name
			 * without an argument list reads its result variable.
			 */
			FreeNode(expp->nd_left);
			expp->nd_left = expp->nd_right = NULLNODE;
			expp->nd_class = Def;
			if (CurrentResultDef)
			{
				expp->nd_def = CurrentResultDef;
				expp->nd_type = CurrentResultDef->df_type;
			}
			else
			{
				expp->nd_def = df;
				expp->nd_type = ResultType(df->df_type);
			}
			return 1;
		}
	}
	expp->nd_class = Call;

	return ChkExCall(expp);
}

/* Turbo Pascal high(x) and low(x): the upper and lower bound of the index
 * type of an array or string, or of a subrange, enumeration, char,
 * boolean or integer type.  The argument may also be a type identifier.
 * The bound is a constant, so the call is replaced by its value.
 */
static int ChkHighLow(struct node *expp, struct node **argp, struct node *name,
		int req)
{
	struct node *p, *left;
	struct type *tp;
	arith lo = 0, hi = 0;

	p = (*argp)->nd_right;
	if (!p)
	{
		Xerror(name, "too few arguments supplied");
		return 0;
	}
	left = p->nd_left;
	if (p->nd_right)
	{
		Xerror(name, "too many arguments supplied");
		return 0;
	}

	struct type *res_tp = int_type;

	if (!options['s'] && left->nd_class == Link && left->nd_symb == '.'
	    && left->nd_left && left->nd_left->nd_class == Name)
	{
		/* FPC/Delphi High/Low/SizeOf(TRecordType.Field) */
		struct scopelist *scl = CurrVis;
		struct def *tdf = 0;
		while (scl)
		{
			if ((tdf = lookup(left->nd_left->nd_IDF, scl->sc_scope, D_INUSE)))
				break;
			scl = nextvisible(scl);
		}
		if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE))
		    && tdf->df_type && tdf->df_type->tp_fund == T_RECORD)
		{
			struct def *fdf = lookup(left->nd_IDF, tdf->df_type->rec_scope, D_INUSE);
			if (fdf && fdf->df_kind == D_FIELD)
				tp = fdf->df_type;
			else
			{
				id_not_declared(left);
				return 0;
			}
		}
		else
		{
			if (!ChkExpression(left))
				return 0;
			MarkUsed(left);
			tp = left->nd_type;
		}
	}
	else if ((left->nd_class == Name || left->nd_class == Def)
		&& ChkLinkOrName(left) && left->nd_class == Def
		&& (left->nd_def->df_kind & (D_TYPE | D_FTYPE)))
		tp = left->nd_def->df_type;
	else if (left->nd_class == Def)
	{
		/* an identified variable or field: ChkLinkOrName() has already
		 * resolved it, so it must not go through ChkExpression() again
		 */
		if (!(left->nd_def->df_kind & (D_VARIABLE | D_FIELD
				| D_FUNCTION | D_VALUE)))
		{
			Xerror(left, "\"high\"/\"low\": variable or type expected");
			return 0;
		}
		MarkUsed(left);
		tp = left->nd_type;
	}
	else
	{
		if (!ChkExpression(left))
			return 0;
		MarkUsed(left);
		tp = left->nd_type;
	}

	if (req == R_SIZEOF || req == R_BITSIZEOF)
	{
		/* sizeof(x) / bitsizeof(x): byte or bit size of type/variable */
		if (!tp)
		{
			Xerror(left, "\"sizeof\": illegal parameter type");
			return 0;
		}
		hi = (req == R_BITSIZEOF) ? (tp->tp_psize * 8) : tp->tp_psize;
		lo = 0;
	}
	else
	{
		if (tp && IsDynArray(tp))
		{
			if (req == R_LOW)
			{
				lo = 0;
				hi = 0;
			}
			else
			{
				/* high(dynarray) is evaluated at runtime as _dalen(a) - 1 */
				*argp = p;
				expp->nd_type = int_type;
				return 1;
			}
		}
		else if (!options['s'] && tp && tp->tp_fund == T_STRINGCONST)
		{
			lo = 1;
			hi = left->nd_SLE;
		}
		else
		{
			if (tp && tp->tp_fund == T_ARRAY)
			{
				tp = IndexType(tp);
				if (!options['s'] && tp && BaseType(tp) == char_type)
					res_tp = char_type;
			}
			if (!options['s'] && tp && long_type
			    && BaseType(tp) == long_type && !bounded(tp))
			{
				/* High(LongInt): a LongInt constant */
				extern arith max_long;

				lo = -max_long;	/* as Low(Integer): -MaxInt */
				hi = max_long;
				res_tp = long_type;
			}
			else if (!tp || !bounded(tp))
			{
				Xerror(left, "\"high\"/\"low\": illegal parameter type");
				return 0;
			}
			else
			{
				getbounds(tp, &lo, &hi);
				/* High(E) of an enumeration is an E (Turbo,
				 * FPC): Succ(High(E)), X = High(E) */
				if (!options['s'] && BaseType(tp)->tp_fund == T_ENUMERATION
				    && BaseType(tp) != bool_type)
					res_tp = BaseType(tp);
			}
		}
	}

	expp->nd_class = Value;
	expp->nd_symb = (res_tp == char_type) ? STRING : INTEGER;
	expp->nd_type = res_tp;
	expp->nd_INT = (req == R_HIGH || req == R_SIZEOF || req == R_BITSIZEOF) ? hi : lo;
	FreeNode(expp->nd_left);
	FreeNode(expp->nd_right);
	expp->nd_left = expp->nd_right = NULLNODE;
	return 1;
}

/* Turbo51's Ofs(T.f.g[i]): the offset of a component in record type T,
 * a constant (Example 3 names the fields of an EEPROM layout so). The
 * argument is still unchecked: a type name, then field selections and
 * array selections with constant indices. */
static int t51_type_off(struct node *nd, struct type **tpp, arith *off)
{
	struct def *df;
	struct type *tp;

	switch (nd->nd_class)
	{
		case Name:
			df = lookfor(nd, CurrVis, 0);
			if (!df || df->df_kind != D_TYPE || !df->df_type)
				return 0;
			*tpp = df->df_type;
			*off = 0;
			return 1;
		case Link:
			if (nd->nd_symb != '.' || !nd->nd_left
			    || !t51_type_off(nd->nd_left, &tp, off))
				return 0;
			if (tp->tp_fund != T_RECORD)
				return 0;
			df = lookup(nd->nd_IDF, tp->rec_scope, D_INUSE);
			if (!df || df->df_kind != D_FIELD)
				return 0;
			*off += df->fld_off;
			*tpp = df->df_type;
			return 1;
		case Arrsel:
		{
			arith lo, hi;

			if (!t51_type_off(nd->nd_left, &tp, off) || tp->tp_fund != T_ARRAY)
				return 0;
			if (!ChkExpression(nd->nd_right) || nd->nd_right->nd_class != Value)
				return 0;
			getbounds(IndexType(tp), &lo, &hi);
			*off += (nd->nd_right->nd_INT - lo) * tp->arr_elsize;
			*tpp = tp->arr_elem;
			return 1;
		}
	}
	return 0;
}

/* The argument of a builtin that has to be a string: a string variable, a
 * character string or a single character.  With "varaccess" it must be a
 * string variable, because the builtin changes it.
 */
static struct node *getstrarg(struct node **argp, int varaccess,
		struct node *name, char *what)
{
	struct node *left = getarg(argp, 0, varaccess, name, NULLTYPE);

	if (!left)
		return 0;
	if (varaccess)
	{
		if (!IsTurboString(BaseType(left->nd_type)))
		{
			Xerror(left, what);
			return 0;
		}
	}
	else if (!StrOperandType(BaseType(left->nd_type)))
	{
		Xerror(left, what);
		return 0;
	}
	return left;
}

static int is_const_num(struct node *nd)
{
	if (!nd)
		return 0;
	if (nd->nd_class == Cast && nd->nd_right)
		nd = nd->nd_right;
	return nd->nd_class == Value && (nd->nd_symb == INTEGER || nd->nd_symb == REAL);
}

static double const_num_val(struct node *nd)
{
	if (nd->nd_class == Cast && nd->nd_right)
		nd = nd->nd_right;
	if (nd->nd_symb == REAL)
		return strtod(nd->nd_REL, (char **) 0);
	return (double) nd->nd_INT;
}

static int can_fold_real1(struct node *nd, int req)
{
	double v;
	if (!is_const_num(nd))
		return 0;
	v = const_num_val(nd);
	if ((req == R_LN || req == R_LOG10 || req == R_LOG2) && v <= 0.0)
		return 0;
	if (req == R_SQRT && v < 0.0)
		return 0;
	if ((req == R_TRUNC || req == R_ROUND || req == R_FLOOR || req == R_CEIL)
	    && (v < -(double) max_int || v > (double) max_int))
		return 0;
	return 1;
}

static int ChkStandard(struct node *expp, struct node *left)
{
	/*	Check a call of a standard procedure or function
	 */

	struct node *arg = expp;
	struct node *name = left;
	int req;

	assert(left->nd_class == Def);

	req = left->nd_def->df_value.df_reqname;

	switch (req)
	{
	case R_ABS:
	case R_SQR:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = left->nd_type;
		if ((left->nd_class == Value && expp->nd_type->tp_fund != T_REAL)
		    || (!options['s'] && is_const_num(left)))
			cstcall(expp, req);
		break;

	case R_SIN:
	case R_COS:
	case R_EXP:
	case R_LN:
	case R_SQRT:
	case R_ARCTAN:
	case R_LOG10:
	case R_LOG2:
	case R_FRAC:
	case R_INT:
	case R_DEGTORAD:
	case R_RADTODEG:
	case R_ARCSIN:
	case R_ARCCOS:
	case R_TAN:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = real_type;
		if (BaseType(left->nd_type)->tp_fund == T_INTEGER
				|| BaseType(left->nd_type)->tp_fund == T_LONG)
		{
			arg->nd_left = MkNode(Cast, NULLNODE, arg->nd_left, &dot);
			arg->nd_left->nd_type = real_type;
		}
		if (!options['s'] && can_fold_real1(arg->nd_left, req))
			cstcall(expp, req);
		break;

	case R_TRUNC:
		if (!(left = getarg(&arg, T_REAL, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = int_type;
		if (!options['s'] && can_fold_real1(left, req))
			cstcall(expp, req);
		break;

	case R_ROUND:
		if (!(left = getarg(&arg, options['s'] ? T_REAL : T_NUMERIC, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = int_type;
		if (!options['s'] && BaseType(left->nd_type) != real_type)
		{
			if (left->nd_class == Value)
			{
				arith iv = left->nd_INT;
				expp->nd_class = Value;
				expp->nd_symb = INTEGER;
				expp->nd_INT = iv;
				FreeNode(expp->nd_left);
				FreeNode(expp->nd_right);
				expp->nd_left = expp->nd_right = NULLNODE;
			}
		}
		else if (!options['s'] && can_fold_real1(left, req))
			cstcall(expp, req);
		break;

	case R_ORD:
		if (!(left = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE )))
			return 0;
		if (BaseType(left->nd_type)->tp_fund == T_LONG)
		{
			arg->nd_left = MkNode(IntReduc, NULLNODE, arg->nd_left, &dot);
			arg->nd_left->nd_type = int_type;
		}
		expp->nd_type = int_type;
		if (left->nd_class == Value)
			cstcall(expp, R_ORD);
		break;

	case R_CHR:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = char_type;
		if (left->nd_class == Value)
			cstcall(expp, R_CHR);
		break;

	case R_SUCC:
	case R_PRED:
	{
		struct node *step = NULLNODE;
		if (!(left = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE )))
			return 0;
		/* ISO 7185 6.6.6.4: the result has the host type of a subrange */
		expp->nd_type = BaseType(left->nd_type);
		if (!options['s'] && arg->nd_right)
		{
			if (!(step = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
				return 0;
			if (BaseType(left->nd_type) != long_type &&
			    BaseType(step->nd_type) == long_type)
			{
				arg->nd_left = MkNode(IntReduc, NULLNODE, arg->nd_left, &dot);
				arg->nd_left->nd_type = int_type;
				step = arg->nd_left;
			}
		}
		if (left->nd_class == Value && (!step || step->nd_class == Value))
		{
			if (options['R'])
				cstcall(expp, req);
			else if (!options['s'])
			{
				arith lo, hi, d = step ? step->nd_INT : (arith) 1;
				arith r = (req == R_SUCC) ? (left->nd_INT + d) : (left->nd_INT - d);
				if (!bounded(BaseType(left->nd_type)))
					cstcall(expp, req);
				else
				{
					getbounds(BaseType(left->nd_type), &lo, &hi);
					if (r >= lo && r <= hi)
						cstcall(expp, req);
				}
			}
		}
		break;
	}

	case R_ODD:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = bool_type;
		if (left->nd_class == Value)
			cstcall(expp, R_ODD);
		break;

	case R_LENGTH:
		/* Turbo/FPC length(x): length of a string (element 0 or string
		 * literal), dynamic array (runtime header), or static/conformant
		 * array (element count).
		 */
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = int_type;
		if (left->nd_type->tp_fund == T_STRINGCONST)
			cstcall(expp, R_LENGTH);
		else if (!options['s'] && BaseType(left->nd_type) == char_type)
		{
			expp->nd_class = Value;
			expp->nd_symb = INTEGER;
			expp->nd_INT = 1;
			FreeNode(expp->nd_left);
			FreeNode(expp->nd_right);
			expp->nd_left = expp->nd_right = NULLNODE;
		}
		else if (IsTurboString(BaseType(left->nd_type)) ||
			 IsDynArray(BaseType(left->nd_type)))
			;
		else if (!options['s'] && IsPcharType(BaseType(left->nd_type)))
			;
		else if (BaseType(left->nd_type)->tp_fund == T_ARRAY)
		{
			struct type *atp = BaseType(left->nd_type);
			if (!IsConformantArray(atp))
			{
				arith lo, hi;
				getbounds(IndexType(atp), &lo, &hi);
				expp->nd_class = Value;
				expp->nd_symb = INTEGER;
				expp->nd_INT = hi - lo + 1;
				FreeNode(expp->nd_left);
				FreeNode(expp->nd_right);
				expp->nd_left = expp->nd_right = NULLNODE;
			}
		}
		else
		{
			Xerror(name, "unexpected parameter type");
			return 0;
		}
		break;

	case R_HIGH:
	case R_LOW:
		if (!ChkHighLow(expp, &arg, name, req))
			return 0;
		break;
	case R_SIZEOF:
	case R_BITSIZEOF:
		/* Turbo/FPC sizeof(x) / bitsizeof(x) */
		if (!ChkHighLow(expp, &arg, name, req))
			return 0;
		break;

	case R_RANDOM:
	{
		/* random: a real in [0, 1); random(n): an integer in [0, n) */
		int noarg = arg->nd_right == NULLNODE;

		if (noarg)	/* insert a dummy parameter */
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		if (!noarg && !options['s'] && long_type
		    && BaseType(left->nd_type) == long_type)
		{
			/* Random(n) for a LongInt n: the runtime's is an
			 * Integer one */
			arg->nd_left = MkNode(IntReduc, NULLNODE, left, &dot);
			arg->nd_left->nd_type = int_type;
			left = arg->nd_left;
		}
		if (!noarg && !(BaseType(left->nd_type)->tp_fund & T_INTEGER))
		{
			Xerror(name, "unexpected parameter type");
			return 0;
		}
		expp->nd_type = noarg ? real_type : int_type;
		break;
	}

	case R_PARAMCOUNT:
		if (!arg->nd_right)	/* insert a dummy parameter */
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_PARAMSTR:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_INTTOSTR:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_UPCASE:
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		if (BaseType(left->nd_type)->tp_fund == T_CHAR)
		{
			expp->nd_type = char_type;
			if (!options['s'] && left->nd_class == Value)
				cstcall(expp, R_UPCASE);
		}
		else if (StrOperandType(BaseType(left->nd_type)))
			expp->nd_type = turbo_string255_type;
		else
		{
			Xerror(name, "unexpected parameter type");
			return 0;
		}
		break;

	case R_LOWERCASE:
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		if (BaseType(left->nd_type)->tp_fund == T_CHAR)
		{
			expp->nd_type = char_type;
			if (!options['s'] && left->nd_class == Value)
				cstcall(expp, R_LOWERCASE);
		}
		else if (StrOperandType(BaseType(left->nd_type)))
			expp->nd_type = turbo_string255_type;
		else
		{
			Xerror(name, "unexpected parameter type");
			return 0;
		}
		break;

	case R_STRTOINT:
		if (!getstrarg(&arg, 0, name, "\"strtoint\": string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_STRTOINTDEF:
		if (!getstrarg(&arg, 0, name, "\"strtointdef\": string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_GETTICKCOUNT64:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_CONCAT:
	{
		struct node *first;
		struct type *ftp;

		if (!arg->nd_right)
		{
			Xerror(name, "too few arguments supplied");
			return 0;
		}
		first = arg->nd_right->nd_left;
		if (!ChkExpression(first))
			return 0;
		MarkUsed(first);
		ftp = BaseType(first->nd_type);
		arg = arg->nd_right;
		if (!options['s'] && IsDynArray(ftp))
		{
			while (arg->nd_right)
			{
				struct node *nx = getarg(&arg, T_ARRAY, 0, name, NULLTYPE);
				if (!nx || !TstTypeEquiv(ftp, BaseType(nx->nd_type)))
				{
					Xerror(name, "\"concat\": matching dynamic arrays expected");
					return 0;
				}
			}
			expp->nd_type = ftp;
			break;
		}
		if (!(IsTurboString(ftp) || first->nd_type->tp_fund == T_STRINGCONST
		      || ftp->tp_fund == T_CHAR || IsCharArray(ftp)))
		{
			Xerror(name, "\"concat\": string expected");
			return 0;
		}
		while (arg->nd_right)
		{
			if (!getstrarg(&arg, 0, name, "\"concat\": string expected"))
				return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;
	}

	case R_FLOOR:
	case R_CEIL:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		if (!options['s'] && can_fold_real1(left, req))
			cstcall(expp, req);
		break;

	case R_POWER:
	{
		struct node *a, *b;
		if (!(a = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(b = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		if (!options['s'] && is_const_num(a) && is_const_num(b))
		{
			double bv = const_num_val(a), ev = const_num_val(b);
			if (bv >= 0.0 || (double)(long)ev == ev)
				cstcall(expp, R_POWER);
		}
		break;
	}

	case R_ARCTAN2:
	{
		struct node *a, *b;
		if (!(a = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(b = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		if (!options['s'] && is_const_num(a) && is_const_num(b))
			cstcall(expp, R_ARCTAN2);
		break;
	}

	case R_MIN:
	case R_MAX:
	{
		struct node *a, *b;
		if (!(a = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(b = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (a->nd_type == real_type || b->nd_type == real_type)
			expp->nd_type = real_type;
		else if (BaseType(a->nd_type) == long_type || BaseType(b->nd_type) == long_type)
			expp->nd_type = long_type;
		else
			expp->nd_type = int_type;
		if (!options['s'] && is_const_num(a) && is_const_num(b))
			cstcall(expp, req);
		break;
	}

	case R_FORMAT:
	{
		struct node *p, *alist;
		if (!getstrarg(&arg, 0, name, "\"format\": format string expected"))
			return 0;
		p = arg->nd_right;
		if (!p)
		{
			Xerror(name, "too few arguments supplied");
			return 0;
		}
		arg = p;
		alist = p->nd_left;
		if (alist->nd_class == Xset)
		{
			struct node *cur;
			for (cur = alist->nd_right; cur; cur = cur->nd_right)
			{
				struct node *el = cur->nd_left;
				struct type *etp;
				if (el->nd_class == Link && el->nd_symb == UPTO)
				{
					node_error(el, "\"format\": range not allowed in argument list");
					return 0;
				}
				if (!ChkExpression(el))
					return 0;
				MarkUsed(el);
				etp = BaseType(el->nd_type);
				if (!(etp->tp_fund & (T_ORDINAL | T_REAL | T_POINTER | T_STRINGCONST | T_STRING))
				    && !IsTurboString(etp) && !IsString(etp))
				{
					node_error(el, "\"format\": unsupported argument type");
					return 0;
				}
			}
			alist->nd_type = emptyset_type;
		}
		else
		{
			if (!ChkExpression(alist))
				return 0;
			MarkUsed(alist);
		}
		expp->nd_type = turbo_string255_type;
		break;
	}

	case R_ERASE:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_INTTOHEX:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;

	case R_FLOATTOSTR:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_STRTOFLOAT:
		if (!getstrarg(&arg, 0, name, "\"strtofloat\": string expected"))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_TRIM:
	case R_TRIMLEFT:
	case R_TRIMRIGHT:
	case R_NUMB2USA:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_STRINGOFCHAR:
		if (!(left = getarg(&arg, T_CHAR, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_DUPESTRING:
		if (!getstrarg(&arg, 0, name, "\"dupestring\": string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_NOW:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_ENCODEDATE:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_OFS:
	{
		struct type *tp;
		arith off;

		if (!arg->nd_right || arg->nd_right->nd_right
		    || !t51_type_off(arg->nd_right->nd_left, &tp, &off))
		{
			Xerror(name, "\"ofs\": a component of a record type expected (T.field)");
			return 0;
		}
		expp->nd_class = Value;
		expp->nd_symb = INTEGER;
		expp->nd_type = int_type;
		expp->nd_INT = off;
		FreeNode(expp->nd_left);
		FreeNode(expp->nd_right);
		expp->nd_left = expp->nd_right = NULLNODE;
		return 1;
	}

	case R_INCLUDE:
	case R_EXCLUDE:
	case R_CHANGE:
	{
		struct node *snd, *end;
		if (!(snd = getarg(&arg, T_SET, 2, name, NULLTYPE)))
			return 0;
		if (snd->nd_class == Def && (snd->nd_def->df_flags & D_CONSTPAR))
		{
			node_error(snd, "assignment to a const parameter");
			return 0;
		}
		if (!(end = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE)))
			return 0;
		if (!TstAssCompat(ElementType(snd->nd_type), end->nd_type))
		{
			Xerror(name, "incompatible set element type");
			return 0;
		}
		expp->nd_type = NULLTYPE;
		break;
	}

	case R_ASSIGNED:
	{
		struct node *p = arg->nd_right;
		if (!p)
		{
			Xerror(name, "too few arguments supplied");
			return 0;
		}
		arg = p;
		left = p->nd_left;
		if (left->nd_class == NameOrCall)
		{
			if (!ChkLinkOrName(left->nd_left))
				return 0;
			left->nd_type = left->nd_left->nd_type;
			MarkUsed(left->nd_left);
		}
		else
		{
			if (!ChkExpression(left))
				return 0;
			MarkUsed(left);
		}
		if (!(BaseType(left->nd_type)->tp_fund & (T_POINTER | T_ROUTINE))
		    && !IsDynArray(BaseType(left->nd_type)))
		{
			Xerror(name, "pointer or procedural variable expected");
			return 0;
		}
		expp->nd_type = bool_type;
		break;
	}

	case R_GETMEM:
		if (!(left = getarg(&arg, T_POINTER, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_FREEMEM:
		if (!(left = getarg(&arg, T_POINTER, 2, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_TRYSTRTOINT:
		if (!getstrarg(&arg, 0, name, "\"trystrtoint\": string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_FILEEXISTS:
		if (!getstrarg(&arg, 0, name, "\"fileexists\": string expected"))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_BSF:
	case R_BSR:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_SIGN:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		if (!options['s'] && is_const_num(left))
			cstcall(expp, R_SIGN);
		break;

	case R_SINCOS:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_REAL, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_REAL, 1, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_FILLWORD:
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_APPEND:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		if (left->nd_type != text_type)
		{
			Xerror(name, "textfile expected");
			return 0;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_CLRSCR:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_GOTOXY:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_POSEX:
		if (!getstrarg(&arg, 0, name, "\"posex\": string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "\"posex\": string expected"))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = int_type;
		break;

	case R_DATE:
	case R_TIME:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_DAYOFWEEK:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_DECODEDATE:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_DECODETIME:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_ENCODETIME:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_FORMATDATETIME:
		if (!getstrarg(&arg, 0, name, "\"formatdatetime\": string expected"))
			return 0;
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_INTPOWER:
	{
		struct node *a, *b;
		if (!(a = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(b = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		if (!options['s'] && is_const_num(a) && b->nd_class == Value)
			cstcall(expp, R_INTPOWER);
		break;
	}

	case R_SUM:
	{
		struct type *atp, *etp;
		if (!(left = getarg(&arg, T_ARRAY, 0, name, NULLTYPE)))
			return 0;
		atp = BaseType(left->nd_type);
		if (IsConformantArray(atp) || IsTurboString(atp))
		{
			Xerror(name, "\"sum\": numeric array expected");
			return 0;
		}
		etp = BaseType(atp->arr_elem);
		if (etp == real_type)
			expp->nd_type = real_type;
		else if (etp->tp_fund == T_INTEGER && atp->arr_elsize == int_size)
			expp->nd_type = int_type;
		else
		{
			Xerror(name, "\"sum\": numeric array expected");
			return 0;
		}
		break;
	}

	case R_IORESULT:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_KEYPRESSED:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_DELAY:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_FILLDWORD:
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_RENAME:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		if (!getstrarg(&arg, 0, name, "\"rename\": string expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_WRITESTR:
	case R_READSTR:
		expp->nd_type = NULLTYPE;
		return 1;

	case R_SETLENGTH:
	{
		struct node *target;
		if (!(target = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (IsTurboString(BaseType(target->nd_type)))
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		else if (IsDynArray(BaseType(target->nd_type)))
		{
			struct type *curtp = BaseType(target->nd_type);
			int dims = 0;
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
			dims = 1;
			while (arg->nd_right)
			{
				if (dims >= 3 || !IsDynArray(curtp->arr_elem))
				{
					Xerror(name, "\"setlength\": too many dimensions");
					return 0;
				}
				curtp = curtp->arr_elem;
				if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
					return 0;
				dims++;
			}
		}
		else
		{
			Xerror(name, "\"setlength\": dynamic array or string expected");
			return 0;
		}
		expp->nd_type = NULLTYPE;
		break;
	}

	case R_FILLCHAR:
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_MOVE:
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_COPY:
	{
		struct node *first;
		struct type *ftp;

		if (!arg->nd_right)
		{
			Xerror(name, "too few arguments supplied");
			return 0;
		}
		first = arg->nd_right->nd_left;
		if (!ChkExpression(first))
			return 0;
		MarkUsed(first);
		ftp = BaseType(first->nd_type);
		arg = arg->nd_right;
		if (!options['s'] && IsDynArray(ftp))
		{
			if (arg->nd_right)
			{
				if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
					return 0;
			}
			if (arg->nd_right)
			{
				if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
					return 0;
			}
			expp->nd_type = ftp;
			break;
		}
		if (!(IsTurboString(ftp) || first->nd_type->tp_fund == T_STRINGCONST
		      || ftp->tp_fund == T_CHAR || IsCharArray(ftp)))
		{
			Xerror(name, "\"copy\": string expected");
			return 0;
		}
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		else if (!options['s'])
		{
			struct node *defc = MkLeaf(Value, &dot);
			defc->nd_symb = INTEGER;
			defc->nd_type = int_type;
			defc->nd_INT = 255;
			arg->nd_right = MkNode(Link, defc, NULLNODE, &dot);
			arg->nd_right->nd_symb = ',';
			arg = arg->nd_right;
		}
		else
		{
			Xerror(name, "too few arguments supplied");
			return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;
	}

	case R_POS:
		if (!getstrarg(&arg, 0, name, "\"pos\": string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "\"pos\": string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_DELETE:
		if (!getstrarg(&arg, 1, name, "\"delete\": string variable expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_INSERT:
		if (!getstrarg(&arg, 0, name, "\"insert\": string expected"))
			return 0;
		if (!getstrarg(&arg, 1, name, "\"insert\": string variable expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_STR:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!getstrarg(&arg, 1, name, "\"str\": string variable expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_VAL:
		if (!getstrarg(&arg, 0, name, "\"val\": string expected"))
			return 0;
		{
			struct node *vnd, *cnd;

			if (!(vnd = getarg(&arg, T_INTEGER | T_LONG | T_REAL, 1, name, NULLTYPE)))
				return 0;
			if (BaseType(vnd->nd_type) != int_type
			    && BaseType(vnd->nd_type) != real_type
			    && !(long_type && BaseType(vnd->nd_type) == long_type))
			{
				Xerror(name, "\"val\": numeric variable expected");
				return 0;
			}
			if (arg->nd_right)
			{
				if (!(cnd = getarg(&arg, T_INTEGER, 1, name, NULLTYPE)))
					return 0;
				if (BaseType(cnd->nd_type) != int_type)
				{
					Xerror(name, "\"val\": integer error code variable expected");
					return 0;
				}
			}
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_RANDOMIZE:
		if (!arg->nd_right)	/* insert a dummy parameter */
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;


	case R_EOF:
	case R_EOLN:
	case R_GET:
	case R_PAGE:
	{
		int st_out;

		if (req == R_PAGE)
		{
			expp->nd_type = NULLTYPE;
			st_out = 1;
		}
		else
		{
			st_out = 0;
			if (req == R_GET)
			{
				expp->nd_type = NULLTYPE;
			}
			else
				expp->nd_type = bool_type;
		}
		if (!arg->nd_right)
		{
			struct node *nd;

			if (!(nd = ChkStdInOut(name->nd_IDF->id_text, st_out)))
				return 0;

			expp->nd_right = MkNode(Link, nd, NULLNODE, &dot);
			expp->nd_right->nd_symb = ',';
			arg = arg->nd_right;
		}
		else
		{
			if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE )))
				return 0;
			if ((req == R_PAGE || req == R_EOLN) && left->nd_type != text_type)
			{
				Xerror(name, "textfile expected");
				return 0;
			}
		}
		break;

	}
	case R_REWRITE:
	case R_PUT:
	case R_RESET:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE )))
			return 0;
		if (!options['s'] && req != R_PUT && arg->nd_right)
		{
			/* Turbo/p2c 2-arg reset(f, filename) / rewrite(f, filename)
			 * or reset(f, recsize) */
			if (!ChkExpression(arg->nd_right->nd_left))
				return 0;
			MarkUsed(arg->nd_right->nd_left);
			{
				struct type *t2 = BaseType(arg->nd_right->nd_left->nd_type);
				if (!(IsTurboString(t2) || t2->tp_fund == T_STRINGCONST
				      || t2->tp_fund == T_CHAR || IsCharArray(t2)
				      || (t2->tp_fund & (T_INTEGER | T_LONG))))
				{
					Xerror(name, "filename string or record size expected");
					return 0;
				}
			}
			arg = arg->nd_right;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_DIVMOD:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 1, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 1, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_READKEY:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = char_type;
		break;

	case R_SETTEXTBUF:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, 0, 1, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_STRINGREPLACE:
		if (!getstrarg(&arg, 0, name, "\"stringreplace\": string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "\"stringreplace\": string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "\"stringreplace\": string expected"))
			return 0;
		if (!(left = getarg(&arg, T_SET | T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_LEFTSTR:
	case R_RIGHTSTR:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	/* === Wave 12 builtins === */
	case R_FINALIZE:
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_MARK:
		if (!(left = getarg(&arg, T_POINTER, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_RELEASE:
		if (!(left = getarg(&arg, T_POINTER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_INTTOBIN:
	case R_OCTSTR:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;

	case R_DEC2NUMB:
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_HEX2DEC:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_REVERSESTRING:
	case R_QUOTEDSTR:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_ANSIREPLACESTR:
	case R_ANSIREPLACETEXT:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_COMPARETEXT:
	case R_COMPARESTR:
	case R_RPOS:
	case R_INDEX:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_SAMETEXT:
	case R_SAMESTR:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_DELCHARS:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_CHAR, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_PADLEFT:
	case R_PADRIGHT:
		/* Supports both PadLeft(s, w[, ch]) and AddChar(ch, s, w) */
		if (!arg->nd_right) { Xerror(name, "too few arguments supplied"); return 0; }
		if (name->nd_IDF && (!strcmp(name->nd_IDF->id_text, "addchar")
		                     || !strcmp(name->nd_IDF->id_text, "addcharr")))
		{
			if (!(left = getarg(&arg, T_CHAR, 0, name, NULLTYPE)))
				return 0;
			if (!getstrarg(&arg, 0, name, "string expected"))
				return 0;
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		else
		{
			if (!getstrarg(&arg, 0, name, "string expected"))
				return 0;
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
			if (arg->nd_right)
			{
				if (!(left = getarg(&arg, T_CHAR, 0, name, NULLTYPE)))
					return 0;
			}
		}
		expp->nd_type = turbo_string255_type;
		break;

	case R_COUNTCHAR:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_CHAR, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_STRLEN:
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		if (BaseType(left->nd_type)->tp_fund != T_POINTER
		    && !StrOperandType(BaseType(left->nd_type)))
		{
			Xerror(name, "pchar or string expected");
			return 0;
		}
		expp->nd_type = int_type;
		break;

	case R_SUBSTR:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;

	case R_BOOLTOSTR:
		if (!(left = getarg(&arg, T_ENUMERATION, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_ENUMERATION, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;

	case R_STRTOBOOL:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_FLOATTOSTRF:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_ORDINAL, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_STRTOFLOATDEF:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_TRYSTRTOFLOAT:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_REAL, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_RANDOMRANGE:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_RANDG:
	case R_FMOD:
	case R_HYPOT:
	case R_LOGN:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_COSH:
	case R_SINH:
	case R_TANH:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = real_type;
		break;

	case R_ISNAN:
	case R_ISINFINITE:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_POPCNT:
	case R_CARD:
		if (!(left = getarg(&arg, (req == R_CARD) ? T_SET : (T_INTEGER | T_LONG | T_SET), 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		if (left->nd_class == Set && left->nd_set)
		{
			int nw = (int)(left->nd_type->tp_size / word_size);
			int wi;
			arith cnt = 0;
			for (wi = 0; wi < nw; wi++)
			{
				unsigned long v = (unsigned long)left->nd_set[wi];
				if (word_size == 2)
					v &= 0xFFFFUL;
				else
					v &= 0xFFFFFFFFUL;
				while (v)
				{
					cnt += (arith)(v & 1UL);
					v >>= 1;
				}
			}
			expp->nd_class = Value;
			expp->nd_symb = INTEGER;
			expp->nd_INT = cnt;
			FreeNode(expp->nd_left);
			FreeNode(expp->nd_right);
			expp->nd_left = expp->nd_right = NULLNODE;
			return 1;
		}
		break;

	case R_BCD:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_HI:
	case R_LO:
	case R_SWAP:
	case R_SWAPENDIAN:
	case R_NTOBE:
	case R_NTOLE:
		/* Turbo51: Hi(p)/Lo(p) of a pointer, which is a word there */
		if (!(left = getarg(&arg, T_INTEGER | T_LONG
				| ((req == R_HI || req == R_LO) && !options['s']
				   && pointer_size == int_size ? T_POINTER : 0),
				0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_IFTHEN:
	{
		struct node *cnd, *a, *b;
		if (!(cnd = getarg(&arg, T_ENUMERATION, 0, name, NULLTYPE)))
			return 0;
		if (!(a = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(b = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
		}
		else
			b = NULLNODE;
		if (StrOperandType(BaseType(a->nd_type)))
			expp->nd_type = turbo_string255_type;
		else if (BaseType(a->nd_type) == real_type || (b && BaseType(b->nd_type) == real_type))
			expp->nd_type = real_type;
		else
			expp->nd_type = BaseType(a->nd_type);
		break;
	}

	case R_INRANGE:
	{
		struct node *v, *lo, *hi;
		if (!(v = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(lo = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(hi = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;
	}

	case R_ENSURERANGE:
	{
		struct node *v, *lo, *hi;
		if (!(v = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(lo = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(hi = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = (BaseType(v->nd_type) == real_type
		                 || BaseType(lo->nd_type) == real_type
		                 || BaseType(hi->nd_type) == real_type)
		                ? real_type : int_type;
		break;
	}

	case R_ISLEAPYEAR:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_GETDATE:
	case R_GETTIME:
		if (!(left = getarg(&arg, T_INTEGER, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_DAYSBETWEEN:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_WEEKSINYEAR:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_STRTODATE:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (arg->nd_right)
		{
			/* optional FormatSettings argument */
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = real_type;
		break;

	case R_SCANDATETIME:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = real_type;
		break;

	case R_GETTIMESTAMP:
		if (!(left = getarg(&arg, T_RECORD, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_CLOCK:
	case R_WHEREXY:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_CRTNOOP:
		while (arg->nd_right)
		{
			if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		if (!expp->nd_right)
			expp->nd_right = ZeroParam();
		expp->nd_type = NULLTYPE;
		return 1;

	case R_FILESIZE:
	case R_FILEPOS:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_SEEK:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TRUNCATE:
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_GETTEMPFILENAME:
		while (arg->nd_right)
		{
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
		}
		if (!expp->nd_right)
			expp->nd_right = ZeroParam();
		expp->nd_type = turbo_string255_type;
		return 1;

	case R_EXECUTEPROCESS:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		while (arg->nd_right)
		{
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = int_type;
		return 1;

	case R_GETENV:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	/* Exception & TStringList internal dispatch */
	case R_EXC_CREATE:
		if (arg->nd_right && arg->nd_right->nd_right)
		{
			/* Exception.CreateFmt(fmt, [args]): desugar to Exception.Create(Format(fmt, [args])) */
			struct node *fmt_fn = MkLeaf(Def, &expp->nd_token);
			struct node *fmt_call;
			fmt_fn->nd_def = mk_std_method_def(R_FORMAT, 1);
			fmt_fn->nd_type = std_type;
			fmt_call = MkNode(Call, fmt_fn, arg->nd_right, &expp->nd_token);
			fmt_call->nd_symb = '(';
			arg->nd_right = MkNode(Link, fmt_call, NULLNODE, &expp->nd_token);
			arg->nd_right->nd_symb = ',';
			if (!ChkStandard(fmt_call, fmt_fn))
				return 0;
			expp->nd_type = exception_type;
			return 1;
		}
		if (arg->nd_right)
		{
			if (!getstrarg(&arg, 0, name, "string expected"))
				return 0;
		}
		else
			arg->nd_right = ZeroParam();
		expp->nd_type = exception_type;
		return 1;

	case R_TSL_CREATE:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		expp->nd_type = tstringlist_type;
		return 1;

	case R_TSL_FREE:
	case R_TSL_CLEAR:
	case R_TSL_SORT:
		/* arg->nd_right->nd_left is already-checked sl variable */
		arg = arg->nd_right;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_ADD:
		arg = arg->nd_right;
		if (arg->nd_right && arg->nd_right->nd_right)
		{
			/* 2-argument FPC formatted sl.Add(fmt, [args]): desugar to sl.Add(Format(fmt, [args])) */
			struct node *fmt_fn = MkLeaf(Def, &expp->nd_token);
			struct node *fmt_call;
			fmt_fn->nd_def = mk_std_method_def(R_FORMAT, 1);
			fmt_fn->nd_type = std_type;
			fmt_call = MkNode(Call, fmt_fn, arg->nd_right, &expp->nd_token);
			fmt_call->nd_symb = '(';
			arg->nd_right = MkNode(Link, fmt_call, NULLNODE, &expp->nd_token);
			arg->nd_right->nd_symb = ',';
			if (!ChkStandard(fmt_call, fmt_fn))
				return 0;
			arg = arg->nd_right;
		}
		else if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_TSL_INDEXOF:
		arg = arg->nd_right;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_TSL_DELETE:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_FIND:
		arg = arg->nd_right;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_TSL_LOAD:
	case R_TSL_SAVE:
		arg = arg->nd_right;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_GET:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_TSL_SET:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_GETTEXT:
	case R_TSL_GETCOMMA:
	case R_TSL_GETDELIM:
		arg = arg->nd_right;
		expp->nd_type = turbo_string255_type;
		break;

	case R_TSL_SETTEXT:
	case R_TSL_SETCOMMA:
	case R_TSL_SETDELIM:
		arg = arg->nd_right;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	/* Wave 13 builtins & methods */
	case R_STR_EQ:
	case R_STR_NE:
	case R_STR_LT:
	case R_STR_LE:
	case R_STR_GT:
	case R_STR_GE:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_COMPAREBYTE:
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, 0, 2, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_FORMATFLOAT:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = turbo_string255_type;
		break;

	case R_COMPAREVALUE:
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
			return 0;
		if (arg->nd_right)
		{
			/* optional epsilon for real CompareValue */
			if (!(left = getarg(&arg, T_NUMERIC, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = int_type;
		break;

	case R_ISVALIDDATE:
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = bool_type;
		break;

	case R_EXTDIR:
	case R_EXTPATH:
	case R_EXTNAME:
	case R_EXTEXT:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_CHGEXT:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_CONCATPATHS:
		if (!(left = getarg(&arg, T_ARRAY, 0, name, tstrarray_type)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_FILEGETATTR:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_FINDFIRST:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_RECORD, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_FINDNEXT:
		if (!(left = getarg(&arg, T_RECORD, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_FINDCLOSE:
		if (!(left = getarg(&arg, T_RECORD, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_ADDDELIM:
		arg = arg->nd_right;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_ADDSTRINGS:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, 0, 0, name, tstrarray_type)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_CSORT:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_TOARR:
		arg = arg->nd_right;
		expp->nd_type = tstrarray_type;
		break;

	case R_TSL_INSERT:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TSL_EXCH:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TLST_CREATE:
		if (!arg->nd_right)
			arg->nd_right = ZeroParam();
		expp->nd_type = tlist_type;
		return 1;

	case R_TLST_FREE:
	case R_TLST_CLEAR:
		arg = arg->nd_right;
		expp->nd_type = NULLTYPE;
		break;

	case R_TLST_ADD:
	case R_TLST_INDEXOF:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_POINTER | T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = int_type;
		break;

	case R_TLST_INSERT:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_POINTER | T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TLST_DELETE:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TLST_EXCH:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_TLST_FIRST:
	case R_TLST_LAST:
		arg = arg->nd_right;
		expp->nd_type = gen_pointer_type;
		break;

	case R_TLST_GET:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = gen_pointer_type;
		break;

	case R_TLST_SET:
		arg = arg->nd_right;
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		if (!(left = getarg(&arg, T_POINTER | T_INTEGER, 0, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_STR_SPLIT:
	{
		struct node *seps;
		/* arg->nd_right->nd_left is already-checked receiver string */
		arg = arg->nd_right;
		if (!arg->nd_right)
		{
			Xerror(name, "too few arguments supplied");
			return 0;
		}
		seps = arg->nd_right->nd_left;
		if (seps && seps->nd_class == Xset)
		{
			/* Fold separator array/set of char literals [' ', LineEnding, ...] into a string constant */
			char sbuf[256];
			int slen = 0;
			struct node *el;
			for (el = seps->nd_right; el; el = el->nd_right)
			{
				struct node *v = el->nd_left;
				if (!ChkExpression(v))
					return 0;
				MarkUsed(v);
				if (v->nd_class == Value && BaseType(v->nd_type) == char_type && slen < 255)
					sbuf[slen++] = (char)v->nd_INT;
				else if (v->nd_class == Value && v->nd_type->tp_fund == T_STRINGCONST && v->nd_SLE > 0 && slen < 255)
					sbuf[slen++] = v->nd_STR[0];
			}
			sbuf[slen] = '\0';
			{
				struct string *str = (struct string *)malloc(sizeof(struct string));
				struct node *sn = MkLeaf(Value, &seps->nd_token);
				str->s_length = slen;
				str->s_str = (char *)malloc((size_t)slen + 1);
				memcpy(str->s_str, sbuf, (size_t)slen + 1);
				sn->nd_symb = STRING;
				sn->nd_token.tk_data.tk_str = str;
				sn->nd_type = standard_type(T_STRINGCONST, 1, (arith)slen);
				RomString(sn);
				FreeNode(seps);
				arg->nd_right->nd_left = sn;
			}
			arg = arg->nd_right;
		}
		else if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (arg->nd_right)
		{
			/* optional TStringSplitOptions (enum or int) */
			if (!(left = getarg(&arg, T_ENUMERATION | T_INTEGER, 0, name, NULLTYPE)))
				return 0;
		}
		expp->nd_type = tstrarray_type;
		break;
	}

	case R_STR_JOIN:
		if (!getstrarg(&arg, 0, name, "string expected"))
			return 0;
		if (!(left = getarg(&arg, T_ARRAY, 0, name, tstrarray_type)))
			return 0;
		expp->nd_type = turbo_string255_type;
		break;

	case R_MAXVALUE:
	case R_MINVALUE:
	case R_SUMOFSQUARES:
	{
		struct node *a1;
		if (!(a1 = getarg(&arg, T_ARRAY | T_POINTER, 0, name, NULLTYPE)))
			return 0;
		if (a1->nd_type->tp_fund == T_POINTER)
		{
			if (!(left = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE)))
				return 0;
			expp->nd_type = (PointedtoType(a1->nd_type) == real_type || req == R_SUMOFSQUARES)
				? real_type : int_type;
		}
		else
		{
			struct type *etp = BaseType(a1->nd_type->arr_elem);
			expp->nd_type = (etp == real_type || req == R_SUMOFSQUARES) ? real_type : int_type;
		}
		break;
	}

	case R_READ:
	case R_READLN:
	case R_WRITE:
	case R_WRITELN:
		/* Reached only when used illegally in expression context (e.g. x := write(1)). */
		expp->nd_type = NULLTYPE;
		return 1;

	case R_PACK:
	case R_UNPACK:
	{
		struct type *tp1, *tp2, *tp3;

		if (req == R_PACK)
		{
			/* pack(a, i, z) */
			if (!(left = getarg(&arg, T_ARRAY, 1, name, NULLTYPE )))
				return 0;
			tp1 = left->nd_type; /* (a) */
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE )))
				return 0;
			tp2 = left->nd_type; /* (i) */
			if (!(left = getarg(&arg, T_ARRAY, 1, name, NULLTYPE )))
				return 0;
			tp3 = left->nd_type; /* (z) */
		}
		else
		{
			/* unpack(z, a, i) */
			if (!(left = getarg(&arg, T_ARRAY, 1, name, NULLTYPE )))
				return 0;
			tp3 = left->nd_type; /* (z) */
			if (!(left = getarg(&arg, T_ARRAY, 1, name, NULLTYPE )))
				return 0;
			tp1 = left->nd_type; /* (a) */
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE )))
				return 0;
			tp2 = left->nd_type; /* (i) */
		}
		if (IsPacked(tp1))
		{
			Xerror(name, "unpacked array expected");
			return 0;
		}
		if (!TstAssCompat(IndexType(tp1), tp2))
		{
			Xerror(name, "ordinal constant expected");
			return 0;
		}
		if (!IsPacked(tp3))
		{
			Xerror(name, "packed array expected");
			return 0;
		}
		if (!TstTypeEquiv(tp1->arr_elem, tp3->arr_elem))
		{
			Xerror(name, "component types of arrays not equal");
			return 0;
		}
		expp->nd_type = NULLTYPE;
		break;
	}

	case R_NEW:
	case R_DISPOSE:
		if (req == R_NEW && !options['s'] && arg->nd_right && !arg->nd_right->nd_right)
		{
			/* Turbo/FPC function-call form: p := New(TPointerType) */
			struct node *a1 = arg->nd_right->nd_left;
			if (a1 && a1->nd_class == Name)
			{
				struct scopelist *scl = CurrVis;
				struct def *tdf = 0;
				while (scl)
				{
					if ((tdf = lookup(a1->nd_IDF, scl->sc_scope, D_INUSE)))
						break;
					scl = nextvisible(scl);
				}
				if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE))
				    && tdf->df_type && tdf->df_type->tp_fund == T_POINTER)
				{
					a1->nd_class = Def;
					a1->nd_def = tdf;
					a1->nd_type = tdf->df_type;
					arg = arg->nd_right;
					expp->nd_type = tdf->df_type;
					break;
				}
			}
		}
		if (!(left = getarg(&arg, T_POINTER, req == R_NEW ? 2 : 0, name, NULLTYPE )))
			return 0;
		if (arg->nd_right)
		{
			/* varargs new/dispose(p,c1,.....) */
			struct selector *sel;
			arith i;

			if (PointedtoType(left->nd_type) ->tp_fund != T_RECORD)
				break;
			sel = PointedtoType(left->nd_type) ->rec_sel;
			do
			{
				if (!sel || (!sel->sel_ptrs && !sel->sel_list))
					break;

				arg = arg->nd_right;
				left = arg->nd_left;

				/* ISO : COMPILETIME CONSTANTS NOT PERMITTED */
				if (!ChkConstant(left))
					return 0;

				if (!TstCompat(left->nd_type, sel->sel_type))
				{
					node_error(left, "type incompatibility in caselabel");
					return 0;
				}

				if (sel->sel_ptrs)
				{
					i = left->nd_INT - sel->sel_lb;
					if (i < 0 || i >= sel->sel_ncst)
					{
						node_error(left, "case constant: out of bounds");
						return 0;
					}

					sel = sel->sel_ptrs[i];
				}
				else
				{
					struct sel_entry *e;
					for (e = sel->sel_list; e; e = e->se_next)
						if (e->se_val == left->nd_INT)
							break;
					sel = e ? e->se_sub : 0;
				}
			} while (arg->nd_right);

			FreeNode(expp->nd_right->nd_right);
			expp->nd_right->nd_right = NULLNODE;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_INC:
	case R_DEC:
		/* inc(v) / inc(v, n): v := succ(v, n) for an ordinal or pointer
		 * variable v, with the usual range check against v's type.
		 */
		if (!(left = getarg(&arg, T_ORDINAL | T_POINTER, 2, name, NULLTYPE )))
			return 0;
		if (left->nd_class == Def && (left->nd_def->df_flags & D_INLOOP))
		{
			node_error(left, "assignment to a control variable");
			return 0;
		}
		if (left->nd_class == Def && (left->nd_def->df_flags & D_CONSTPAR))
		{
			node_error(left, "assignment to a const parameter");
			return 0;
		}
		if (arg->nd_right)
		{
			struct node *amount;
			if (!(amount = getarg(&arg, T_INTEGER | T_LONG, 0, name, NULLTYPE )))
				return 0;
			if (BaseType(left->nd_type) != long_type &&
			    BaseType(amount->nd_type) == long_type)
			{
				arg->nd_left = MkNode(IntReduc, NULLNODE, arg->nd_left, &dot);
				arg->nd_left->nd_type = int_type;
			}
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_ASSIGN:
		/* Turbo Pascal assign(f, name) */
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		{
			/* Turbo51 Assign(f, WriteProc): a driver for text file f */
			extern arith sfr_base;
			struct node *pn = arg->nd_right ? arg->nd_right->nd_left : NULLNODE;
			struct def *pdf = 0;

			/* the parser may have made the name a call already */
			if (pn && (pn->nd_class == Call || pn->nd_class == NameOrCall)
			    && !pn->nd_right && pn->nd_left
			    && (pn->nd_left->nd_class == Name || pn->nd_left->nd_class == Def))
			{
				struct node *in = pn->nd_left;

				pdf = in->nd_class == Def ? in->nd_def : t51_lookup(in->nd_IDF->id_text);
				if (pdf && (pdf->df_kind & (D_PROCEDURE | D_FUNCTION)))
				{
					pn->nd_left = NULLNODE;
					FreeNode(pn);
					arg->nd_right->nd_left = pn = in;
				}
			}
			else if (pn && pn->nd_class == Name)
				pdf = t51_lookup(pn->nd_IDF->id_text);
			if (sfr_base && !options['s'] && pn && pdf
			    && (pdf->df_kind & (D_PROCEDURE | D_FUNCTION)))
			{
				if (!T51DriverKind(pdf) || !(BaseType(left->nd_type)->tp_fund & T_FILE)
				    || BaseType(left->nd_type) != text_type)
				{
					Xerror(name, "a Text file and a procedure without parameters or with one Char parameter expected");
					return 0;
				}
				pn->nd_class = Def;
				pn->nd_def = pdf;
				pn->nd_type = pdf->df_type;
				pdf->df_flags |= D_USED;
				arg = arg->nd_right;	/* the procedure is taken */
				expp->nd_type = NULLTYPE;
				break;
			}
		}
		if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
			return 0;
		if (!(left->nd_type->tp_fund == T_STRINGCONST ||
		      IsTurboString(BaseType(left->nd_type)) ||
		      BaseType(left->nd_type)->tp_fund == T_CHAR))
		{
			Xerror(name, "unexpected parameter type");
			return 0;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_CLOSE:
		/* Turbo Pascal close(f) */
		if (!(left = getarg(&arg, T_FILE, 2, name, NULLTYPE)))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	case R_EXIT:
		if (!options['s'] && arg->nd_right)
		{
			struct type *rtp;
			if (!CurrentFuncDef || !CurrentFuncDef->prc_res)
			{
				Xerror(name, "exit with value outside function");
				return 0;
			}
			if (!(left = getarg(&arg, 0, 0, name, NULLTYPE)))
				return 0;
			rtp = ResultType(CurrentFuncDef->df_type);
			if (rtp == int_type && left->nd_type == long_type)
			{
				arg->nd_left = MkNode(IntReduc, NULLNODE, left, &dot);
				arg->nd_left->nd_type = int_type;
				left = arg->nd_left;
			}
			else if (rtp == long_type && left->nd_type == int_type)
			{
				arg->nd_left = MkNode(IntCoerc, NULLNODE, left, &dot);
				arg->nd_left->nd_type = long_type;
				left = arg->nd_left;
			}
			if (!TstAssCompat(rtp, left->nd_type))
			{
				Xerror(name, "type incompatibility in exit value");
				return 0;
			}
			if (left->nd_type == emptyset_type)
				left->nd_type = rtp;
			CurrentFuncDef->df_flags |= D_SET;
			if (CurrentResultDef)
				CurrentResultDef->df_flags |= D_SET;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_BREAK:
	case R_CONTINUE:
		if (!LoopDepth)
		{
			Xerror(name, "not inside a loop");
			return 0;
		}
		expp->nd_type = NULLTYPE;
		break;

	case R_HALT:
		if (!arg->nd_right) /* insert 0 parameter */
			arg->nd_right = ZeroParam();
		if (!(left = getarg(&arg, T_INTEGER, 0, name, NULLTYPE )))
			return 0;
		expp->nd_type = NULLTYPE;
		break;

	default:
		crash("(ChkStandard)");
	}

	if (arg->nd_right)
	{
		Xerror(name, "too many arguments supplied");
		return 0;
	}

	return 1;
}

static int ChkArrow(struct node *expp)
{
	/*	Check an application of the '^' operator.
	 The operand must be a variable of a pointer-type or a
	 variable of a file-type.
	 */

	struct type *tp;

	assert(expp->nd_class == Arrow);
	assert(expp->nd_symb == '^');

	expp->nd_type = error_type;

	if (!options['s'] && expp->nd_right->nd_class == Call)
	{
		if (!ChkExCall(expp->nd_right))
			return 0;
	}
	else if (!ChkVariable(expp->nd_right))
		return 0;

	MarkUsed(expp->nd_right);

	tp = expp->nd_right->nd_type;

	if (!(tp->tp_fund & (T_POINTER | T_FILE)))
	{
		node_error(expp, "\"^\": illegal operand");
		return 0;
	}

	expp->nd_type = PointedtoType(tp);
	return 1;
}

static int ChkArr(struct node *expp)
{
	/*	Check an array selection.
	 The left hand side must be a variable of an array type,
	 and the right hand side must be an expression that is
	 assignment compatible with the array-index.
	 */

	struct type *tpl, *tpr;
	int retval;

	assert(expp->nd_class == Arrsel);
	assert(expp->nd_symb == '[');

	expp->nd_type = error_type;

	/* TStringList indexed read: sl.Strings[i] or sl[i] */
	if (!options['s'] && tstringlist_type && expp->nd_left)
	{
		struct node *sl = NULLNODE;
		int free_link = 0;
		if (expp->nd_left->nd_class == Link && expp->nd_left->nd_symb == '.'
		    && !strcmp(expp->nd_left->nd_IDF->id_text, "strings")
		    && is_tsl_root_var(expp->nd_left->nd_left))
		{
			sl = expp->nd_left->nd_left;
			free_link = 1;
		}
		else if (expp->nd_left->nd_class == Name && is_tsl_root_var(expp->nd_left))
		{
			struct scopelist *scl = CurrVis;
			struct def *df = 0;
			while (scl)
			{
				if ((df = lookup(expp->nd_left->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (df && df->df_type == tstringlist_type)
				sl = expp->nd_left;
		}
		if (sl && ChkVariable(sl) && sl->nd_type == tstringlist_type)
		{
			struct node *idx = expp->nd_right;
			if (!ChkExpression(idx))
				return 0;
			MarkUsed(sl);
			MarkUsed(idx);
			if (free_link)
				free_node(expp->nd_left);
			{
				struct node *fn = MkLeaf(Def, &expp->nd_token);
				struct node *a = MkNode(Link, sl,
					MkNode(Link, idx, NULLNODE, &idx->nd_token),
					&sl->nd_token);
				a->nd_symb = a->nd_right->nd_symb = ',';
				fn->nd_def = mk_std_method_def(R_TSL_GET, 1);
				fn->nd_type = std_type;
				expp->nd_class = Call;
				expp->nd_symb = '(';
				expp->nd_left = fn;
				expp->nd_right = a;
				expp->nd_type = turbo_string255_type;
				return 1;
			}
		}
	}

	/* TList indexed read: list.Items[i] or list[i] */
	if (!options['s'] && tlist_type && expp->nd_left)
	{
		struct node *lst = NULLNODE;
		int free_link = 0;
		if (expp->nd_left->nd_class == Link && expp->nd_left->nd_symb == '.'
		    && !strcmp(expp->nd_left->nd_IDF->id_text, "items")
		    && is_tlst_root_var(expp->nd_left->nd_left))
		{
			lst = expp->nd_left->nd_left;
			free_link = 1;
		}
		else if (expp->nd_left->nd_class == Name)
		{
			struct scopelist *scl = CurrVis;
			struct def *df = 0;
			while (scl)
			{
				if ((df = lookup(expp->nd_left->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (df && df->df_type == tlist_type)
				lst = expp->nd_left;
		}
		if (lst && ChkVariable(lst) && lst->nd_type == tlist_type)
		{
			struct node *idx = expp->nd_right;
			if (!ChkExpression(idx))
				return 0;
			MarkUsed(lst);
			MarkUsed(idx);
			if (free_link)
				free_node(expp->nd_left);
			{
				struct node *fn = MkLeaf(Def, &expp->nd_token);
				struct node *a = MkNode(Link, lst,
					MkNode(Link, idx, NULLNODE, &idx->nd_token),
					&lst->nd_token);
				a->nd_symb = a->nd_right->nd_symb = ',';
				fn->nd_def = mk_std_method_def(R_TLST_GET, 1);
				fn->nd_type = std_type;
				expp->nd_class = Call;
				expp->nd_symb = '(';
				expp->nd_left = fn;
				expp->nd_right = a;
				expp->nd_type = gen_pointer_type;
				return 1;
			}
		}
	}

	/* ISO 10206 string slice: s[lo..hi] */
	if (!options['s'] && expp->nd_right->nd_class == Link
	    && expp->nd_right->nd_symb == UPTO)
	{
		struct node *lo = expp->nd_right->nd_left;
		struct node *hi = expp->nd_right->nd_right;
		retval = ChkExpression(lo);
		MarkUsed(lo);
		retval &= ChkExpression(hi);
		MarkUsed(hi);
		retval &= ChkExpression(expp->nd_left);
		MarkUsed(expp->nd_left);
		if (!retval)
			return 0;
		tpl = BaseType(expp->nd_left->nd_type);
		if (!(IsTurboString(tpl) || tpl->tp_fund == T_STRINGCONST || IsCharArray(tpl)))
		{
			node_error(expp, "string expected for slice");
			return 0;
		}
		if (!(BaseType(lo->nd_type)->tp_fund & (T_INTEGER | T_LONG))
		    || !(BaseType(hi->nd_type)->tp_fund & (T_INTEGER | T_LONG)))
		{
			node_error(expp, "integer bounds expected for slice");
			return 0;
		}
		expp->nd_symb = UPTO;
		expp->nd_type = turbo_string255_type;
		return 1;
	}

	/* Check the index first, so a[a[j]] is checked in order of
	 * evaluation. This to make sure that warnings are generated
	 * in the right order.
	 */
	retval = ChkExpression(expp->nd_right);
	MarkUsed(expp->nd_right);
	if (!options['s'] && (expp->nd_left->nd_class == Name || expp->nd_left->nd_class == Value))
	{
		if (expp->nd_left->nd_class == Name)
		{
			struct def *ldf = lookfor(expp->nd_left, CurrVis, 1);
			if (ldf && ldf->df_kind == D_CONST && ldf->con_const
			    && ldf->con_const->nd_type->tp_fund == T_STRINGCONST)
			{
				retval &= ChkExpression(expp->nd_left);
				if (retval && expp->nd_right->nd_type != error_type)
				{
					tpr = BaseType(expp->nd_right->nd_type);
					if (!(tpr->tp_fund & (T_INTEGER | T_LONG)))
					{
						node_error(expp, "incompatible index type");
						return 0;
					}
					expp->nd_type = char_type;
					return 1;
				}
				return 0;
			}
		}
		else if (expp->nd_left->nd_type->tp_fund == T_STRINGCONST)
		{
			tpr = BaseType(expp->nd_right->nd_type);
			if (!(tpr->tp_fund & (T_INTEGER | T_LONG)))
			{
				node_error(expp, "incompatible index type");
				return 0;
			}
			expp->nd_type = char_type;
			return retval;
		}
	}
	retval &= ChkVariable(expp->nd_left);

	tpl = expp->nd_left->nd_type;
	tpr = expp->nd_right->nd_type;
	if (tpl == error_type || tpr == error_type)
		return 0;

	if (!options['s'] && tpl->tp_fund == T_POINTER)
	{
		struct type *ptp = PointedtoType(tpl);
		if (ptp->tp_fund == T_ARRAY && !IsDynArray(ptp))
		{
			/* Delphi/FPC implicit pointer dereference: p[i] -> p^[i] */
			struct node *ar = MkNode(Arrow, NULLNODE, expp->nd_left, &expp->nd_token);
			ar->nd_symb = '^';
			ar->nd_type = ptp;
			expp->nd_left = ar;
			tpl = ptp;
		}
		else if (ptp != error_type)
		{
			if (!(BaseType(tpr)->tp_fund & (T_INTEGER | T_LONG)))
			{
				node_error(expp, "incompatible index type");
				return 0;
			}
			if (tpr == long_type)
			{
				expp->nd_right = MkNode(IntReduc, NULLNODE, expp->nd_right, &dot);
				expp->nd_right->nd_type = int_type;
			}
			expp->nd_type = ptp;
			return retval;
		}
	}

	if (tpl->tp_fund != T_ARRAY)
	{
		node_error(expp, "not indexing an ARRAY type");
		return 0;
	}

	/* Type of the index must be assignment compatible with
	 the index type of the array.
	 */
	if (!TstCompat(IndexType(tpl), tpr))
	{
		node_error(expp, "incompatible index type");
		return 0;
	}

	if (tpr == long_type)
	{
		expp->nd_right = MkNode(IntReduc, NULLNODE, expp->nd_right, &dot);
		expp->nd_right->nd_type = int_type;
	}

	expp->nd_type = tpl->arr_elem;
	return retval;
}

static int done_before(struct node *expp)
{
	return 1;
}

static int no_var_access(struct node *expp)
{
	node_error(expp, "variable-access expected");
	return 0;
}

static int ChkVarCall(struct node *expp)
{
	if (!options['s'] && expp->nd_class == Call && expp->nd_left
	    && expp->nd_right && !expp->nd_right->nd_right)
	{
		struct node *left = expp->nd_left;
		if (left->nd_class == Name)
		{
			struct scopelist *scl = CurrVis;
			struct def *df = 0;
			while (scl)
			{
				if ((df = lookup(left->nd_IDF, scl->sc_scope, D_INUSE)))
					break;
				scl = nextvisible(scl);
			}
			if (df && (df->df_kind & (D_TYPE | D_FTYPE)))
			{
				struct node *argnd = expp->nd_right->nd_left;
				if (ChkVariable(argnd))
				{
					struct type *dst = df->df_type;
					expp->nd_right->nd_left = NULLNODE;
					FreeNode(left);
					FreeNode(expp->nd_right);
					expp->nd_class = Cast;
					expp->nd_symb = '(';
					expp->nd_left = NULLNODE;
					expp->nd_right = argnd;
					expp->nd_type = dst;
					return 1;
				}
				return 0;
			}
		}
	}
	return no_var_access(expp);
}

static int ChkVarNameOrCall(struct node *expp)
{
	if (!options['s'] && expp->nd_class == NameOrCall && expp->nd_left
	    && CurrentFuncDef && CurrentFuncDef->prc_res && CurrentResultDef)
	{
		if (ChkLinkOrName(expp->nd_left) && expp->nd_left->nd_class == Def
		    && expp->nd_left->nd_def == CurrentFuncDef)
		{
			FreeNode(expp->nd_left);
			expp->nd_left = NULLNODE;
			expp->nd_right = NULLNODE;
			expp->nd_class = Def;
			expp->nd_def = CurrentResultDef;
			expp->nd_type = CurrentResultDef->df_type;
			return 1;
		}
	}
	return no_var_access(expp);
}

int (*ExprChkTable[])(struct node*) =
{
#ifdef DEBUG
	ChkValue,
#else
	done_before,
#endif
	ChkExLinkOrName,
	ChkUnOper,
	ChkBinOper,
	ChkSet,
	NodeCrash,
	ChkExCall,
	ChkNameOrCall,
	ChkArrow,
	ChkArr,
	done_before,	/* Def: checked already (a method's receiver) */
	ChkExLinkOrName,
	done_before,	/* LinkDef: likewise */
	NodeCrash,
	NodeCrash,
	NodeCrash
	};

	int (*VarAccChkTable[])(struct node*) =
	{
		no_var_access,
		ChkLinkOrName,
		no_var_access,
		no_var_access,
		no_var_access,
		NodeCrash,
		ChkVarCall,
		ChkVarNameOrCall,
		ChkArrow,
		ChkArr,
		done_before,
		ChkLinkOrName,
		done_before,
		no_var_access,
		no_var_access,
		no_var_access
		};
