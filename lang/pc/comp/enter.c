/* H I G H   L E V E L   S Y M B O L   E N T R Y */

#include	<stdio.h>
#include	<stdlib.h>
#include	<string.h>
#include	<alloc.h>
#include	<assert.h>
#include	<em_arith.h>
#include	<em_label.h>

#include    "parameters.h"
#include	"LLlex.h"
#include	"def.h"
#include	"idf.h"
#include	"main.h"
#include	"node.h"
#include	"scope.h"
#include	"type.h"
#include	"progs.h"
#include	"oop.h"
#include	"enter.h"
#include	"lookup.h"

extern int ImportingUnit, compiling_unit, unit_private;	/* (def.c, code.c) */
#ifdef DBSYMTAB
#include	"stab.h"
#endif

extern int proclevel;
extern int parlevel;



struct def *Enter(char *name, long kind, struct type *type, int pnam)
{
	/*	Enter a definition for "name" with kind "kind" and type
	 "type" in the Current Scope. If it is a standard name, also
	 put its number in the definition structure, and mark the
	 name as set, to inhibit warnings about used before set.
	 */
	struct def *df;

	df = define(str2idf(name, 0), CurrentScope, kind);
	df->df_type = type;
	if (pnam)
	{
		df->df_value.df_reqname = pnam;
		df->df_flags |= D_SET;
	}
#ifdef DBSYMTAB
	else if (options['g'])
		stb_string(df, kind);
#endif /*  DBSYMTAB */
	return df;
}

struct def *StdInputDef = 0;
struct def *StdOutputDef = 0;

void EnterProgList(struct node *Idlist)
{
	struct node *idlist = Idlist;
	struct def *df;

	for (; idlist; idlist = idlist->nd_next)
		if (!strcmp(input, idlist->nd_IDF->id_text)
				|| !strcmp(output, idlist->nd_IDF->id_text))
		{
			/* the occurence of input or output as program- 
			 * parameter is their declaration as a GLOBAL
			 *  variable of type text
			 */
			if ( (df = define(idlist->nd_IDF, CurrentScope,
			D_VARIABLE)) )
			{
				df->df_type = text_type;
				df->df_flags |= (D_SET | D_PROGPAR | D_NOREG);
				if (!strcmp(input, idlist->nd_IDF->id_text))
				{
					df->var_name = input;
					StdInputDef = df;
					set_inp();
				}
				else
				{
					df->var_name = output;
					StdOutputDef = df;
					set_outp();
				}
#ifdef DBSYMTAB
				if (options['g'])
					stb_string(df, D_VARIABLE);
#endif /*  DBSYMTAB */
			}
		}
		else if (!options['s'] && !strcmp("stderr", idlist->nd_IDF->id_text))
		{
			if ( (df = define(idlist->nd_IDF, CurrentScope, D_VARIABLE)) )
			{
				df->df_type = text_type;
				df->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
				df->var_name = "_pstderr";
#ifdef DBSYMTAB
				if (options['g'])
					stb_string(df, D_VARIABLE);
#endif /*  DBSYMTAB */
			}
		}
		else
		{
			if ( (df = define(idlist->nd_IDF, CurrentScope,
			D_PARAMETER)) )
			{
				df->df_type = error_type;
				df->df_flags |= D_PROGPAR;
				df->var_name = idlist->nd_IDF->id_text;
			}
		}

	FreeNode(Idlist);
	if (!options['s'])
		EnsureImplicitStdFiles();
}

void EnsureImplicitStdFiles(void)
{
	/* Turbo Pascal / FPC: ensure input and output exist in PervasiveScope
	 * if not explicitly listed in program(...). Placing them in
	 * PervasiveScope with dedicated internal symbol names lets user code
	 * shadow "input" or "output" in GlobalScope without colliding, while
	 * Write/WriteLn/Read/ReadLn still bind to StdInputDef/StdOutputDef.
	 */
	struct def *df;

	if (!StdInputDef)
	{
		df = define(str2idf(input, 0), PervasiveScope, D_VARIABLE);
		if (df)
		{
			df->df_type = text_type;
			df->df_flags |= (D_SET | D_USED | D_PROGPAR | D_NOREG);
			df->var_name = "_pstdin";
			StdInputDef = df;
			set_inp();
		}
	}
	if (!StdOutputDef)
	{
		df = define(str2idf(output, 0), PervasiveScope, D_VARIABLE);
		if (df)
		{
			df->df_type = text_type;
			df->df_flags |= (D_SET | D_USED | D_PROGPAR | D_NOREG);
			df->var_name = "_pstdout";
			StdOutputDef = df;
			set_outp();
		}
	}
	if (StdInputDef && !lookup(str2idf("stdin", 0), PervasiveScope, D_INUSE))
	{
		df = define(str2idf("stdin", 0), PervasiveScope, D_VARIABLE);
		if (df)
		{
			df->df_type = text_type;
			df->df_flags |= (D_SET | D_USED | D_PROGPAR | D_NOREG | D_TCINIT);
			df->var_name = StdInputDef->var_name;
		}
	}
	if (StdOutputDef && !lookup(str2idf("stdout", 0), PervasiveScope, D_INUSE))
	{
		df = define(str2idf("stdout", 0), PervasiveScope, D_VARIABLE);
		if (df)
		{
			df->df_type = text_type;
			df->df_flags |= (D_SET | D_USED | D_PROGPAR | D_NOREG | D_TCINIT);
			df->var_name = StdOutputDef->var_name;
		}
	}
}

void EnterImplicitStdFiles(void)
{
	EnsureImplicitStdFiles();
}

void EnterEnumList(struct node *Idlist, struct type *type)
{
	/*	Put a list of enumeration literals in the symbol table.
	 They all have type "type". Also assign numbers to them.
	 Supports FPC/Delphi explicit values via idlist->nd_right.
	 */
	struct def *df, *df1 = 0;
	struct node *idlist = Idlist;
	arith cur = 0, minv = 0, maxv = -1;
	int first = 1;

	type->enm_ncst = 0;
	type->enm_lb = 0;
	for (; idlist; idlist = idlist->nd_next)
	{
		if (idlist->nd_right && idlist->nd_right->nd_class == Value)
			cur = idlist->nd_right->nd_INT;
		if ( (df = define(idlist->nd_IDF, CurrentScope, D_ENUM)) )
		{
			df->df_type = type;
			df->enm_val = (unsigned int)cur;
			df->df_flags |= D_SET;
			if (first)
			{
				minv = maxv = cur;
				first = 0;
			}
			else
			{
				if (cur < minv) minv = cur;
				if (cur > maxv) maxv = cur;
			}
			if (!df1)
			{
				type->enm_enums = df;
			}
			else
				df1->enm_next = df;
			df1 = df;
		}
		cur++;
	}
	if (!first)
	{
		type->enm_lb = minv;
		type->enm_ncst = (unsigned int)(maxv + 1);
	}
	FreeNode(Idlist);
}

void EnterFieldList(struct node *Idlist, struct type *type,
		struct scope *scope, arith *addr, unsigned short packed)
{
	/*	Put a list of fields in the symbol table.
	 They all have type "type", and are put in scope "scope".
	 */
	struct def *df;
	struct node *idlist = Idlist;

	for (; idlist; idlist = idlist->nd_next)
		if ( (df = define(idlist->nd_IDF, scope, D_FIELD)) )
		{
			df->df_type = type;
			if (packed)
			{
				df->fld_flags |= F_PACKED;
				df->fld_off = align(*addr, type->tp_palign);
				*addr = df->fld_off + type->tp_psize;
			}
			else
			{
				df->fld_off = align(*addr, type->tp_align);
				*addr = df->fld_off + type->tp_size;
			}
		}
	FreeNode(Idlist);
}

void EnterVarList(struct node *Idlist, struct type *type, int local)
{
	/*	Enter a list of identifiers representing variables into the
	 name list. "type" represents the type of the variables.
	 "local" is set if the variables are declared local to a
	 procedure.
	 */
	struct def *df;
	struct node *idlist = Idlist;
	struct scopelist *sc = CurrVis;

	for (; idlist; idlist = idlist->nd_next)
	{
		if (!(df = define(idlist->nd_IDF, CurrentScope, D_VARIABLE)))
			continue; /* skip this identifier */
		df->df_type = type;
		if (local)
		{
			/* subtract size, which is already aligned, of
			 * variable to the offset, as the variable list
			 * exists only local to a procedure
			 */
			/* (a local keeps its word also with Turbo51's
			 * byte storage, lookup.c: mach/i51 keeps a
			 * procedure's locals at fixed addresses when it
			 * reads and writes them as words only) */
			sc->sc_scope->sc_off -= type->tp_size;
			df->var_off = sc->sc_scope->sc_off;
		}
		else
		{ /* Global name */
			df->var_name = df->df_idf->id_text;
			df->var_byte = T51Narrow(type);
			if (HidesImport(df->df_idf))
			{
				/* the unit's variable of this name keeps it */
				char *nm = malloc(strlen(df->var_name) + 4);

				sprintf(nm, "_h_%s", df->var_name);
				df->var_name = nm;
			}
			else if (T51Bytes() && type->tp_size <= word_size
				 && (BaseType(type)->tp_fund & (T_ORDINAL | T_POINTER))
				 && (ImportingUnit || (compiling_unit && !unit_private)))
			{
				/* a unit's interface variable: in internal RAM
				 * (mach/i51 "__idata"), as Turbo51 keeps it, under
				 * the same name in the unit and wherever it is
				 * imported, so that the unit's asm can name it */
				char *nm = malloc(strlen(df->var_name) + 8);

				sprintf(nm, "%s__idata", df->var_name);
				df->var_name = nm;
			}
			df->df_flags |= D_NOREG;
		}
#ifdef DBSYMTAB
		if (options['g'])
			stb_string(df, D_VARIABLE);
#endif /*  DBSYMTAB */
	}
	FreeNode(Idlist);
}


static void LinkParam(struct paramlist **parlist, struct def *df, int sec_start)
{
	static struct paramlist *pr;

	if (!*parlist)
		*parlist = pr = new_paramlist();
	else
	{
		pr->next = new_paramlist();
		pr = pr->next;
	}
	pr->par_def = df;
	pr->par_sec_start = (unsigned char)sec_start;
}


arith EnterParamList(struct node *fpl, struct paramlist **parlist)
{
	arith nb_pars = (proclevel > 1) ? pointer_size : 0;
	struct node *id;
	struct type *tp;
	struct def *df;

	if (SelfParamType)
	{
		/* a method (oop.c): self comes first */
		if ( (df = define(str2idf("self", 0), CurrentScope, D_VARIABLE)) )
		{
			df->var_off = nb_pars;
			nb_pars += SelfParamVar ? pointer_size : SelfParamType->tp_size;
			LinkParam(parlist, df, 1);
			df->df_type = SelfParamType;
			df->df_flags |= SelfParamVar ? (D_VARPAR | D_USED | D_SET)
				: (D_VALPAR | D_SET | D_USED);
		}
		SelfParamType = 0;
	}

	for (; fpl; fpl = fpl->nd_right)
	{
		assert(fpl->nd_class == Link);

		tp = fpl->nd_type;
		for (id = fpl->nd_left; id; id = id->nd_next)
			if ( (df = define(id->nd_IDF, CurrentScope, D_VARIABLE)) )
			{
				df->var_off = nb_pars;
				if (fpl->nd_INT & D_VARPAR || IsConformantArray(tp))
					nb_pars += pointer_size;
				else
					nb_pars += tp->tp_size;
				LinkParam(parlist, df, id == fpl->nd_left);
				df->df_type = tp;
				df->df_flags |= fpl->nd_INT;
				if (id->nd_right)
				{
					df->var_init = id->nd_right;
					id->nd_right = NULLNODE;
				}
			}

		while (IsConformantArray(tp))
		{
			/* we need room for the descriptors */

			tp->arr_sclevel = CurrentScope->sc_level;
			tp->arr_cfdescr = nb_pars;
			nb_pars += 3 * word_size;
			tp = tp->arr_elem;
		}
	}
	return nb_pars;
}

arith EnterParTypes(struct node *fpl, struct paramlist **parlist)
{
	/* parameters.h in heading of procedural and functional
	 parameters (only types are important, not the names).
	 */
	arith nb_pars = 0;
	struct node *id;
	struct type *tp;
	struct def *df;

	for (; fpl; fpl = fpl->nd_right)
	{
		tp = fpl->nd_type;
		for (id = fpl->nd_left; id; id = id->nd_next)
			if ( (df = new_def()) )
			{
				if (fpl->nd_INT & D_VARPAR || IsConformantArray(tp))
					nb_pars += pointer_size;
				else
					nb_pars += tp->tp_size;
				LinkParam(parlist, df, id == fpl->nd_left);
				df->df_type = tp;
				df->df_flags |= fpl->nd_INT;
				if (id->nd_right)
				{
					df->var_init = id->nd_right;
					id->nd_right = NULLNODE;
				}
			}
		while (IsConformantArray(tp))
		{
			nb_pars += 3 * word_size;
			tp = tp->arr_elem;
		}
	}
	return nb_pars;
}

