/* L O O K U P   R O U T I N E S */

#include	<stdlib.h>
#include	<alloc.h>
#include	<em_arith.h>
#include	<em_label.h>
#include	<assert.h>

#include    "parameters.h"
#include	"LLlex.h"
#include	"def.h"
#include	"idf.h"
#include	"misc.h"
#include	"node.h"
#include	"scope.h"
#include	"type.h"
#include	"lookup.h"
#include	"main.h"
#include	"Lpars.h"
#include	"options.h"
#include	<string.h>

/* Turbo51: the 8051 SFRs, bits and interrupt vectors of its System unit
 * (turbo51.com/documentation/8051-pascal-system-unit). On a target with
 * an SFR window (em_pc -Y<base>, the i51 platforms) a name that is not
 * declared anywhere else is looked up here, so a declaration of the same
 * name in the program always wins and no ISO program changes meaning.
 */
arith sfr_base = 0;

static const struct t51_sfr { const char *name; int addr; } t51_sfrs[] = {
	{"p0", 0x80}, {"sp", 0x81}, {"dpl", 0x82}, {"dph", 0x83},
	{"pcon", 0x87}, {"tcon", 0x88}, {"tmod", 0x89}, {"tl0", 0x8A},
	{"tl1", 0x8B}, {"th0", 0x8C}, {"th1", 0x8D}, {"p1", 0x90},
	{"scon", 0x98}, {"sbuf", 0x99}, {"p2", 0xA0}, {"ie", 0xA8},
	{"p3", 0xB0}, {"ip", 0xB8}, {"psw", 0xD0}, {"acc", 0xE0},
	{"b", 0xF0}, {0, 0}
};

static const struct t51_bit { const char *name; int addr, bit; } t51_bits[] = {
	{"tf1", 0x88, 7}, {"tr1", 0x88, 6}, {"tf0", 0x88, 5}, {"tr0", 0x88, 4},
	{"ie1", 0x88, 3}, {"it1", 0x88, 2}, {"ie0", 0x88, 1}, {"it0", 0x88, 0},
	{"sm0", 0x98, 7}, {"sm1", 0x98, 6}, {"sm2", 0x98, 5}, {"ren", 0x98, 4},
	{"tb8", 0x98, 3}, {"rb8", 0x98, 2}, {"ti", 0x98, 1}, {"ri", 0x98, 0},
	{"ea", 0xA8, 7}, {"es", 0xA8, 4}, {"et1", 0xA8, 3}, {"ex1", 0xA8, 2},
	{"et0", 0xA8, 1}, {"ex0", 0xA8, 0},
	{"rd", 0xB0, 7}, {"wr", 0xB0, 6}, {"t1", 0xB0, 5}, {"t0", 0xB0, 4},
	{"int1", 0xB0, 3}, {"int0", 0xB0, 2}, {"txd", 0xB0, 1}, {"rxd", 0xB0, 0},
	{"ps", 0xB8, 4}, {"pt1", 0xB8, 3}, {"px1", 0xB8, 2}, {"pt0", 0xB8, 1},
	{"px0", 0xB8, 0},
	{"cy", 0xD0, 7}, {"ac", 0xD0, 6}, {"f0", 0xD0, 5}, {"rs1", 0xD0, 4},
	{"rs0", 0xD0, 3}, {"ov", 0xD0, 2}, {"p", 0xD0, 0},
	{0, 0, 0}
};

static const struct t51_const { const char *name; int value; } t51_consts[] = {
	{"bell", 0x07}, {"bs", 0x08}, {"tab", 0x09}, {"lf", 0x0A},
	{"cr", 0x0D}, {"eof", 0x1A}, {"esc", 0x1B}, {"del", 0x7F},
	{"external0", 0x03}, {"timer0", 0x0B}, {"external1", 0x13},
	{"timer1", 0x1B}, {"serial", 0x23}, {0, 0}
};

struct type *t51_byte_type(void)
{
	static struct type *tp;

	if (!tp) tp = int_subrange_type((arith) 0, (arith) 255);
	return tp;
}

/* The byte at the 8051 direct address addr ($80..$FF: an SFR). */
arith t51_sfr_addr(arith addr)
{
	return sfr_base + addr;
}

static struct def *t51_var(struct idf *id, struct type *tp, int kind,
	arith addr, int bit)
{
	struct def *df = define(id, GlobalScope, D_VARIABLE);

	if (!df) return 0;
	df->df_type = tp;
	df->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
	df->var_name = 0;
	df->var_abs = kind;
	df->var_absaddr = t51_sfr_addr(addr);
	df->var_bit = bit;
	return df;
}

static struct def *t51_predeclared(struct idf *id)
{
	const char *s = id->id_text;
	int i;

	if (!sfr_base || options['s'])
		return 0;
	for (i = 0; t51_sfrs[i].name; i++)
		if (!strcmp(s, t51_sfrs[i].name))
			return t51_var(id, t51_byte_type(), VA_ABSBYTE,
				(arith) t51_sfrs[i].addr, 0);
	for (i = 0; t51_bits[i].name; i++)
		if (!strcmp(s, t51_bits[i].name))
			return t51_var(id, bool_type, VA_ABSBIT,
				(arith) t51_bits[i].addr, t51_bits[i].bit);
	for (i = 0; t51_consts[i].name; i++)
		if (!strcmp(s, t51_consts[i].name))	{
			struct def *df = define(id, GlobalScope, D_CONST);
			struct node *nd;

			if (!df) return 0;
			nd = MkLeaf(Value, &dot);
			nd->nd_symb = INTEGER;
			nd->nd_INT = t51_consts[i].value;
			nd->nd_type = int_type;
			df->df_type = int_type;
			df->con_const = nd;
			df->df_flags |= D_SET | D_USED;
			return df;
		}
	return 0;
}

void remove_def(struct def *df)
{
	struct idf *id= df->df_idf;
	struct def *df1 = id->id_def;

	if( df1 == df ) id->id_def = df->df_next;
	else {
		while( df1 && df1->df_next != df ) df1 = df1->df_next;
		df1->df_next = df->df_next;
	}
	free_def(df);
}

struct def *lookup(struct idf *id, struct scope *scope, long inuse)
{

	struct def *df, *df1;

	/* Look in the chain of definitions of this "id" for one with scope
	   "scope".
	*/
	for( df = id->id_def, df1 = 0;
	     df && df->df_scope != scope;
	     df1 = df, df = df->df_next ) { /* nothing */ }

	if( df )	{
		/* Found it
		*/
		if( df1) {
			/* Put the definition in front
			*/
			df1->df_next = df->df_next;
			df->df_next = id->id_def;
			id->id_def = df;
		}
		while( df->df_kind & inuse ) {
			assert(df->usd_def != 0);
			df=df->usd_def;
		}
	}

	return df;
}


struct def *lookfor(struct node *id, struct scopelist *vis, int give_error)
{

	struct def *df, *tmp_df;
	struct scopelist *sc = vis;

	while( sc )	{
		df = lookup(id->nd_IDF, sc->sc_scope, D_INUSE);
		if( df ) {
			while( vis->sc_scope->sc_level >
				sc->sc_scope->sc_level ) {
				if( (tmp_df = define(id->nd_IDF, vis->sc_scope,
					D_INUSE)) )
					tmp_df->usd_def = df;
			    vis = nextvisible(vis);
			}
		/* Since the scope-level of standard procedures is the
		 * same as for the user-defined procedures, the procedure
		 * must be marked as used. Not doing so would mean that
		 * such a procedure could redefined after usage.
		 */
			if( (vis->sc_scope == GlobalScope) &&
			    !lookup(id->nd_IDF, GlobalScope, D_INUSE) ) { 
				if( (tmp_df = define(id->nd_IDF, vis->sc_scope,
					D_INUSE)) )
					tmp_df->usd_def = df;
			}

			return df;
		}
		sc = nextvisible(sc);
	}

	if( (df = t51_predeclared(id->nd_IDF)) )
		return df;

	if( give_error ) id_not_declared(id);

	df = MkDef(id->nd_IDF, vis->sc_scope, D_ERROR);
	return df;
}
