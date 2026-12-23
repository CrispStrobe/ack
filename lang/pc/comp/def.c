/* D E F I N I T I O N   M E C H A N I S M */

#include    "parameters.h"
#include	"debug.h"

#include	<stdlib.h>
#include	<string.h>
#include	<alloc.h>
#include	<assert.h>
#include	<stdio.h>
#include	<em_arith.h>
#include	<em.h>
#include	<em_label.h>

#include	"LLlex.h"
#include	"def.h"
#include	"idf.h"
#include	"main.h"
#include	"misc.h"
#include	"node.h"
#include	"scope.h"
#include	"code.h"
#include	"type.h"
#include	"lookup.h"
#include	"error.h"

static int collides_with_runtime_sym(const char *s);

struct def *MkDef(struct idf *id, struct scope *scope,
		long kind)
{
	/*	Create a new definition structure in scope "scope", with
	 *	id "id" and kind "kind".
	 */
	struct def *df = new_def();

	df->df_idf = id;
	df->df_scope = scope;
	df->df_kind = kind;
	df->df_type = error_type;
	df->df_next = id->id_def;
	id->id_def = df;

	/* enter the definition in the list of definitions in this scope
	 */
	df->df_nextinscope = scope->sc_def;
	scope->sc_def = df;
	if (ImportingUnit)
		df->df_flags |= D_IMPORTED;
	return df;
}

char *PendingProcName;
int ImportingUnit;	/* reading the interface of a unit named in uses */

/* FPC: a program's own declaration hides a name a unit exports.  Both
 * live in the global scope here, so the unit's definition is moved to a
 * scope nothing looks in. */
static struct def *hidden_defs[256];
static int n_hidden;

static void HideImported(struct def *df)
{
	static struct scope hidden;

	df->df_scope = &hidden;
	if (n_hidden < 256)
		hidden_defs[n_hidden++] = df;
}

/* The unit's definition of id that a program declaration hides: U.id
 * still reaches it. */
struct def *HiddenImport(struct idf *id)
{
	int i;

	for (i = 0; i < n_hidden; i++)
		if (hidden_defs[i]->df_idf == id)
			return hidden_defs[i];
	return 0;
}

/* The program declares id again, hiding a unit's export of the same name:
 * the program's object needs a link name of its own. */
int HidesImport(struct idf *id)
{
	return HiddenImport(id) != 0;
}

struct def *define(struct idf *id, struct scope *scope,
		long kind)
{
	/*	Declare an identifier in a scope, but first check if it
	 already has been defined.
	 If so, then check for the cases in which this is legal,
	 and otherwise give an error message.
	 */
	struct def *df;

	if ( (df = lookup(id, scope, 0L)) && (df->df_flags & D_IMPORTED)
	    && !ImportingUnit && !options['s'] && kind != D_INUSE)
	{
		HideImported(df);
		df = 0;
	}
	if ( df )
	{
		if (df->df_kind == D_INUSE)
		{
			if (kind != D_INUSE)
			{
				error("\"%s\" already used in this block", id->id_text);
			}
			return MkDef(id, scope, kind);
		}
		if (df->df_kind == D_ERROR)
		{
			/* used in forward references */
			df->df_kind = kind;
			return df;
		}
		/* other cases fit in an int (assume at least 2 bytes) */
		switch ((int) df->df_kind)
		{

		case D_LABEL:
			/* generate error message somewhere else */
			return NULL;

		case D_PARAMETER:
			if (kind == D_VARIABLE)
				/* program parameter declared as variable */
				return df;
			break;

		case D_FORWTYPE:
			if (kind == D_FORWTYPE)
				return df;
			if (kind == D_TYPE)
			{
				/* forward reference resolved */
				df->df_kind = D_FTYPE;
				return df;
			}
			else
				error("identifier \"%s\" must be a type", id->id_text);
			return NULL;

		case D_FWPROCEDURE:
			if (kind == D_PROCEDURE)
				return df;
			error("procedure identification \"%s\" expected", id->id_text);
			return NULL;

		case D_FWFUNCTION:
			if (kind == D_FUNCTION)
				return df;
			error("function identification \"%s\" expected", id->id_text);
			return NULL;

		}
		if (kind != D_ERROR)
			/* avoid spurious error messages */
			error("identifier \"%s\" already declared", id->id_text);

		return NULL;
	}

	return MkDef(id, scope, kind);
}

/* A routine in the interface of a unit that has the name of a C routine of the
 * runtime.  The unit and the programs that use it need the same link name, and
 * not the C one.
 */
static char *unit_proc_name(struct idf *id)
{
	char buf[256];

	snprintf(buf, sizeof(buf), "_u_%s", id->id_text);
	C_exp(buf);
	return strdup(buf);
}

void DoDirective(struct idf *directive, struct node *nd, struct type *tp,
		struct scopelist *scl, int function)
{
	long kind; /* kind of directive */
	int inp; /* internal or external name */
	int ext = 0; /* directive = EXTERN */
	struct def *df = lookup(directive, PervasiveScope, D_INUSE);

	if (!df)
	{
		if (!is_anon_idf(directive))
			node_error(nd, "\"%s\" unknown directive", directive->id_text);
		return;
	}

	if (df->df_kind == D_FORWARD)
	{
		kind = function ? D_FWFUNCTION : D_FWPROCEDURE;
		inp = (proclevel > 1) || unit_private || collides_with_runtime_sym(nd->nd_IDF->id_text) || HidesImport(nd->nd_IDF);
	}
	else if (df->df_kind == D_EXTERN)
	{
		kind = function ? D_FUNCTION : D_PROCEDURE;
		inp = 0;
		ext = 1;
	}
	else
	{
		node_error(nd, "\"%s\" unknown directive", directive->id_text);
		return;
	}

	if ( (df = define(nd->nd_IDF, CurrentScope, kind)) )
	{
		if (df->df_kind != kind)
		{
			/* identifier already forward declared */
			node_error(nd, "\"%s\" already forward declared",
					nd->nd_IDF->id_text);
			return;
		}

		df->df_type = tp;
		df->prc_vis = scl;
		if ((ImportingUnit || (compiling_unit && !unit_private && !ext))
		    && proclevel <= 1
		    && collides_with_runtime_sym(nd->nd_IDF->id_text))
			df->prc_name = unit_proc_name(nd->nd_IDF);
		else
			df->prc_name = gen_proc_name(nd->nd_IDF, inp);
		if (ext)
		{
			if (!(df->df_flags & D_EXTERNAL) && proclevel > 1)
				tp->prc_nbpar -= pointer_size;
			/* was added for static link which is not needed now.
			 But make sure this is done only once (look at the
			 D_EXTERNAL flag).
			 */
			df->df_flags |= D_EXTERNAL;
		}
		df->df_flags |= D_SET;
	}
}

/* Avoid exporting top-level Pascal procedures under names that collide with
 * C/POSIX runtime symbols called by libpc (e.g. ISO 6.6.4.1 user procedure
 * "write" overriding write(2)).
 */
static int collides_with_runtime_sym(const char *s)
{
	return !strcmp(s, "read") || !strcmp(s, "write") || !strcmp(s, "open")
		|| !strcmp(s, "close") || !strcmp(s, "creat") || !strcmp(s, "lseek")
		|| !strcmp(s, "unlink") || !strcmp(s, "exit") || !strcmp(s, "brk")
		|| !strcmp(s, "sbrk") || !strcmp(s, "main")
		|| !strcmp(s, "malloc") || !strcmp(s, "free")
		|| !strcmp(s, "calloc") || !strcmp(s, "realloc")
		|| !strcmp(s, "memcpy") || !strcmp(s, "strlen")
		|| !strcmp(s, "getenv");
}

struct def *DeclProc(struct node *nd, struct type *tp,
		struct scopelist *scl)
{
	struct def *df;

	if ( (df = define(nd->nd_IDF, CurrentScope, D_PROCEDURE)) )
	{
		df->df_flags |= D_SET;
		if (df->df_kind == D_FWPROCEDURE)
		{
			df->df_kind = D_PROCEDURE; /* identification */

			if (tp->prc_params)
			{
				if (options['s'])
				{
					CurrVis = df->prc_vis;
					node_error(nd, "\"%s\" already declared", nd->nd_IDF->id_text);
				}
				else
				{
					/* Turbo/FPC/p2c: allow repeating parameter list after forward.
					 * Adopt the defining heading's scope/param names if compatible.
					 */
					df->df_type = tp;
					CurrVis = df->prc_vis = scl;
				}
			}
			else
			{
				/* Simulate a call to open_scope(), which has already
				 * been performed in the forward declaration.
				 */
				CurrVis = df->prc_vis;
			}
		}
		else
		{ /* normal declaration */
			df->df_type = tp;
			if (PendingProcName)
			{
				/* Turbo51 interrupt handler: mach/i51's vector
				 * table calls it by this name */
				C_exp(PendingProcName);
				df->prc_name = PendingProcName;
				df->df_flags |= D_USED;
				PendingProcName = 0;
			}
			else
			df->prc_name = gen_proc_name(nd->nd_IDF,
				(proclevel > 1) || unit_private || collides_with_runtime_sym(nd->nd_IDF->id_text) || HidesImport(nd->nd_IDF));
			/* simulate open_scope() */
			CurrVis = df->prc_vis = scl;
		}
		routine_label(df);
	}
	else
		CurrVis = scl; /* simulate open_scope() */

	return df;
}

struct def *
DeclFunc(struct node *nd, struct type *tp,
		struct scopelist *scl)
{
	struct def *df;

	if ( (df = define(nd->nd_IDF, CurrentScope, D_FUNCTION)) )
	{
		df->df_flags &= ~D_SET;
		if (df->df_kind == D_FUNCTION)
		{ /* declaration */
			if (!tp)
			{
				node_error(nd, "\"%s\" illegal function declaration",
						nd->nd_IDF->id_text);
				tp = construct_type(T_FUNCTION, error_type);
			}
			/* simulate open_scope() */
			CurrVis = df->prc_vis = scl;
			df->df_type = tp;
			df->prc_name = gen_proc_name(nd->nd_IDF,
				(proclevel > 1) || unit_private || collides_with_runtime_sym(nd->nd_IDF->id_text) || HidesImport(nd->nd_IDF));
		}
		else
		{ /* identification */
			assert(df->df_kind == D_FWFUNCTION);

			df->df_kind = D_FUNCTION;

			if (tp && !options['s'] && !ParamList(tp) && ParamList(df->df_type))
			{
				/* function f: T; after f(params): T: the forward
				 * declaration's parameters (a method's self) stay */
				CurrVis = df->prc_vis;
			}
			else if (tp)
			{
				if (options['s'])
				{
					CurrVis = df->prc_vis;
					node_error(nd, "\"%s\" already declared", nd->nd_IDF->id_text);
				}
				else
				{
					/* Turbo/FPC/p2c: allow repeating parameter list & result type after forward. */
					df->df_type = tp;
					CurrVis = df->prc_vis = scl;
				}
			}
			else
				CurrVis = df->prc_vis;
		}
		routine_label(df);
	}
	else
		CurrVis = scl; /* simulate open_scope() */

	return df;
}

void EndFunc(struct def *df)
{
	/* assignment to functionname is illegal outside the functionblock */
	df->prc_res = 0;

	/* Give the error about assignment as soon as possible. The
	 * |= assignment inhibits a warning in the main procedure.
	 */
	if (!(df->df_flags & D_SET))
	{
		if (options['s'])
			error("function \"%s\" not assigned", df->df_idf->id_text);
		else
			warning("function \"%s\" not assigned", df->df_idf->id_text);
		df->df_flags |= D_SET;
	}
}

void EndBlock(struct def *block_df)
{
	struct def *tmp_def = CurrentScope->sc_def;
	struct def *df;

	while (tmp_def)
	{
		df = tmp_def;
		/* The length of a usd_def chain is at most 1.
		 * The while is just defensive programming.
		 */
		while (df->df_kind & D_INUSE)
			df = df->usd_def;

		if (!is_anon_idf(df->df_idf) && (df->df_scope == CurrentScope))
		{
			if (!(df->df_kind & (D_ENUM | D_LABEL | D_ERROR)))
			{
				if (!(df->df_flags & D_USED))
				{
					if (!(df->df_flags & D_SET))
					{
						warning("\"%s\" neither set nor used in \"%s\"",
								df->df_idf->id_text, block_df->df_idf->id_text);
					}
					else
					{
						warning("\"%s\" unused in \"%s\"", df->df_idf->id_text,
								block_df->df_idf->id_text);
					}
				}
				else if (!(df->df_flags & D_SET))
				{
					if (!(df->df_flags & D_LOOPVAR))
						warning("\"%s\" not set in \"%s\"", df->df_idf->id_text,
								block_df->df_idf->id_text);
				}
			}

		}
		tmp_def = tmp_def->df_nextinscope;
	}
}
