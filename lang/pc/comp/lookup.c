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

/* ------------------------------------------------------------------ */
/* Turbo51 inline assembly: asm ... end blocks and Assembler procedures */
/* on the 8051 targets. The block's text (LLlex.c, asm_text) is put in   */
/* mach/i51's assembler syntax here and passed on in "mes 15" (be.c,     */
/* asm_block). Names are the program's: SFRs, bits, constants, global    */
/* variables (and their fields), procedures; @labels are the block's own; */
/* Result is the function result area (.fra). Locals and parameters live */
/* on ACK's EM stack and have no address an instruction could name.      */
/* ------------------------------------------------------------------ */

#include	<ctype.h>
#include	<stdio.h>
#include	<em.h>
#include	<em_mes.h>
#include	"error.h"
#include	"desig.h"


static const char *const asm_mnem[] = {
	"acall", "add", "addc", "ajmp", "anl", "cjne", "clr", "cpl", "da", "dec",
	"div", "djnz", "inc", "jb", "jbc", "jc", "jmp", "jnb", "jnc", "jnz", "jz",
	"lcall", "ljmp", "mov", "movc", "movx", "mul", "nop", "orl", "pop", "push",
	"ret", "reti", "rl", "rlc", "rr", "rrc", "setb", "sjmp", "subb", "swap",
	"xch", "xchd", "xrl", 0
};

struct asmbuf {
	char *s;
	size_t n, cap;
};

static void ab_put(struct asmbuf *b, const char *s, size_t n)
{
	if( b->n + n + 1 > b->cap )	{
		b->cap = 2 * (b->n + n + 64);
		b->s = realloc(b->s, b->cap);
		if( !b->s ) fatal("out of memory");
	}
	memcpy(b->s + b->n, s, n);
	b->n += n;
	b->s[b->n] = 0;
}

static void ab_puts(struct asmbuf *b, const char *s)
{
	ab_put(b, s, strlen(s));
}

static void ab_num(struct asmbuf *b, arith v)
{
	char t[32];

	if( v >= 0 && v < 10 ) sprintf(t, "%ld", (long) v);
	else if( v < 0 ) sprintf(t, "-0x%lx", (long) -v);
	else sprintf(t, "0x%lx", (long) v);
	ab_puts(b, t);
}

static int asm_blockno;
static int asm_err;

static void asm_error(char *fmt, const char *arg)
{
	error(fmt, arg);
	asm_err = 1;
}

/* the definition of a name as the statement sees it, or 0 */
struct def *t51_lookup(const char *name)
{
	struct idf *id = str2idf((char *) name, 1);
	struct scopelist *sc;
	struct def *df;

	for( sc = CurrVis; sc; sc = nextvisible(sc) )
		if( (df = lookup(id, sc->sc_scope, D_INUSE)) )
			return df;
	return t51_predeclared(id);
}

/* the bit address of bit n of the byte at the direct address a */
static arith asm_bitaddr(arith a, arith n, const char *name)
{
	if( n < 0 || n > 7 )	{
		asm_error("asm: bit number 0..7 expected after %s", name);
		return 0;
	}
	if( a >= 0x80 && a <= 0xff && a % 8 == 0 )
		return a + n;
	if( a >= 0x20 && a <= 0x2f )
		return (a - 0x20) * 8 + n;
	asm_error("asm: %s is not bit-addressable", name);
	return 0;
}

/* the direct address of a variable declared absolute, or -1 */
static arith asm_direct(struct def *df)
{
	arith a = df->var_absaddr;

	if( sfr_base && a >= sfr_base + 0x80 && a <= sfr_base + 0xff )
		return a - sfr_base;
	return -1;
}

/* a name (lower case) with an optional ".x" part */
/* the Pascal labels an asm block names (asm_name) */
#define ASM_MAXLABS 32
static label asm_labs[ASM_MAXLABS];
static int asm_nlabs;

/* A procedure's EM name: one another unit exports has its plain name
 * (and none yet until a call names it) */
static char *t51_procname(struct def *df)
{
	return df->prc_name ? df->prc_name : df->df_idf->id_text;
}

static void asm_name(struct asmbuf *b, const char *name, const char *sub)
{
	struct def *df;

	if( !sub && (!strcmp(name, "a") || !strcmp(name, "c") || !strcmp(name, "ab")
	    || !strcmp(name, "dptr") || !strcmp(name, "pc")
	    || (name[0] == 'r' && name[1] >= '0' && name[1] <= '7' && !name[2])) )	{
		ab_puts(b, name);
		return;
	}
	if( !sub && !strcmp(name, "result") )	{
		ab_puts(b, ".fra");
		return;
	}
	/* Turbo51's AR0..AR7: the direct addresses of R0..R7 (mach/i51
	 * keeps register bank 0: mach/i51/README) */
	if( !sub && name[0] == 'a' && name[1] == 'r' && name[2] >= '0' && name[2] <= '7'
	    && !name[3] && !t51_lookup(name) )	{
		ab_num(b, (arith) (name[2] - '0'));
		return;
	}
	if( !(df = t51_lookup(name)) )	{
		/* Turbo51's <Function>_Result: the function's Result */
		size_t n = strlen(name);
		char fn[128];

		if( !sub && n > 7 && n - 7 < sizeof(fn)
		    && !strcmp(name + n - 7, "_result") )	{
			memcpy(fn, name, n - 7);
			fn[n - 7] = 0;
			if( (df = t51_lookup(fn)) && df->df_kind == D_FUNCTION )	{
				ab_puts(b, ".fra");
				return;
			}
		}
		asm_error("asm: \"%s\" not declared", name);
		return;
	}
	switch( df->df_kind )	{
	case D_CONST:
		if( sub || !df->con_const || df->con_const->nd_class != Value
		    || !(BaseType(df->df_type)->tp_fund & (T_ORDINAL)) )	{
			asm_error("asm: \"%s\" is not an ordinal constant", name);
			return;
		}
		ab_num(b, df->con_const->nd_INT);
		return;
	case D_ENUM:
		ab_num(b, df->enm_val);
		return;
	case D_PROCEDURE:
	case D_FUNCTION:
		if( sub )	{
			asm_error("asm: parameters of %s have no address (ACK keeps them on the EM stack)", name);
			return;
		}
		ab_puts(b, "_");	/* (mach/i51 names EM's with "_") */
		/* (one another unit exports has its plain name, and none yet
		 * until it is called) */
		ab_puts(b, t51_procname(df));
		return;
	case D_VARIABLE:
		break;
	case D_LABEL:
		/* a label of this block's statements: an EM label, which
		 * mach/i51/be names for this procedure (.Ipl: be.c) */
		if( sub || df->df_scope != BlockScope )	{
			asm_error("asm: %s is a label of another block", name);
			return;
		}
		df->df_flags |= D_USED;
		if( asm_nlabs < ASM_MAXLABS )
			asm_labs[asm_nlabs++] = df->lab_no;
		{
			char t[32];

			sprintf(t, ".Ipl%ld", (long) df->lab_no);
			ab_puts(b, t);
		}
		return;
	default:
		asm_error("asm: \"%s\" cannot be used in an instruction", name);
		return;
	}
	if( df->var_abs == VA_FWD )	{
		/* the symbol the binding program defines as the address
		 * (T51EmitForwards): a bit address for a Boolean, else a
		 * direct one */
		if( sub )	{
			asm_error("asm: %s is absolute Forward: no part of it can be named", name);
			return;
		}
		ab_puts(b, "_t51a_");
		ab_puts(b, df->df_idf->id_text);
		return;
	}
	if( df->var_abs == VA_ABSBIT )	{
		arith a = asm_direct(df);

		if( sub || a < 0 )	{
			asm_error("asm: bit variable %s is not in an SFR", name);
			return;
		}
		ab_num(b, asm_bitaddr(a, df->var_bit, name));
		return;
	}
	if( df->var_abs == VA_ABSBYTE )	{
		arith a = asm_direct(df);

		if( sub && isdigit((unsigned char) *sub) )	{
			if( a < 0 )	{
				asm_error("asm: %s is not a direct address", name);
				return;
			}
			ab_num(b, asm_bitaddr(a, atol(sub), name));
			return;
		}
		if( sub )	{
			asm_error("asm: no field %s here", sub);
			return;
		}
		ab_num(b, a >= 0 ? a : df->var_absaddr);
		return;
	}
	if( !df->var_name )	{
		asm_error("asm: %s is a local variable or parameter: ACK keeps those on the EM stack, where no instruction can name them", name);
		return;
	}
	ab_puts(b, "_");
	ab_puts(b, df->var_name);
	if( sub )	{
		struct type *tp = df->df_type;
		struct def *fd = 0;

		if( isdigit((unsigned char) *sub) )	{
			asm_error("asm: %s is not an SFR (no bit address)", name);
			return;
		}
		if( tp->tp_fund == T_RECORD )
			fd = lookup(str2idf((char *) sub, 1), tp->rec_scope, D_INUSE);
		if( !fd || fd->df_kind != D_FIELD )	{
			asm_error("asm: no field %s here", sub);
			return;
		}
		ab_puts(b, "+");
		ab_num(b, fd->fld_off);
	}
}

/* a number: decimal, $hex, %binary, or Intel's 0A3H / 101B */
static const char *asm_number(struct asmbuf *b, const char *p)
{
	char t[64];
	int n = 0;
	arith v = 0;
	const char *q;

	if( *p == '$' )	{
		v = strtol(p + 1, (char **) &q, 16);
		if( q == p + 1 ) asm_error("asm: hex digits expected after %s", "$");
		ab_num(b, v);
		return q;
	}
	if( *p == '%' )	{
		for( q = p + 1; *q == '0' || *q == '1'; q++ )
			v = 2 * v + (*q - '0');
		if( q == p + 1 ) asm_error("asm: binary digits expected after %s", "%");
		ab_num(b, v);
		return q;
	}
	while( isalnum((unsigned char) p[n]) && n < 63 )	{
		t[n] = tolower((unsigned char) p[n]);
		n++;
	}
	t[n] = 0;
	q = p + n;
	if( n > 1 && t[n - 1] == 'h' )	{
		char *e;

		t[n - 1] = 0;
		v = strtol(t, &e, 16);
		if( *e ) asm_error("asm: bad number %s", t);
	}
	else if( n > 1 && t[n - 1] == 'b' && strspn(t, "01") == (size_t) n - 1 )	{
		int i;

		for( i = 0; i < n - 1; i++ ) v = 2 * v + (t[i] - '0');
	}
	else	{
		char *e;

		v = strtol(t, &e, 10);
		if( *e ) asm_error("asm: bad number %s", t);
	}
	ab_num(b, v);
	return q;
}

/* one instruction's operands (from p to e) */
static void asm_operands(struct asmbuf *b, const char *p, const char *e)
{
	char name[128], sub[128];

	while( p < e )	{
		int n;

		if( isspace((unsigned char) *p) )	{
			p++;
			continue;
		}
		if( *p == ',' || *p == '#' || *p == '+' || *p == '-' || *p == '*'
		    || *p == '/' || *p == '(' || *p == ')' )	{
			ab_put(b, p, 1);
			p++;
			continue;
		}
		if( *p == '$' || *p == '%' || isdigit((unsigned char) *p) )	{
			p = asm_number(b, p);
			continue;
		}
		if( *p == '\'' && p + 2 < e && p[2] == '\'' )	{
			ab_num(b, (arith) (unsigned char) p[1]);
			p += 3;
			continue;
		}
		if( *p == '@' )	{
			p++;
			for( n = 0; p < e && n < 127 && (isalnum((unsigned char) *p) || *p == '_'
			    || (*p == '+' && n > 0)); p++ )
				name[n++] = tolower((unsigned char) *p);
			name[n] = 0;
			if( !strcmp(name, "r0") || !strcmp(name, "r1") || !strcmp(name, "dptr")
			    || !strcmp(name, "a+dptr") || !strcmp(name, "a+pc") )	{
				ab_puts(b, "@");
				ab_puts(b, name);
			}
			else if( n && !strchr(name, '+') )	{
				char t[160];

				sprintf(t, ".A%d_%s", asm_blockno, name);
				ab_puts(b, t);
			}
			else
				asm_error("asm: label or @R0, @R1, @DPTR, @A+DPTR expected after %s", "@");
			continue;
		}
		if( isalpha((unsigned char) *p) || *p == '_' )	{
			for( n = 0; p < e && n < 127 && (isalnum((unsigned char) *p) || *p == '_'); p++ )
				name[n++] = tolower((unsigned char) *p);
			name[n] = 0;
			sub[0] = 0;
			if( p + 1 < e && *p == '.' && (isalnum((unsigned char) p[1]) || p[1] == '_') )	{
				p++;
				for( n = 0; p < e && n < 127 && (isalnum((unsigned char) *p) || *p == '_'); p++ )
					sub[n++] = tolower((unsigned char) *p);
				sub[n] = 0;
			}
			asm_name(b, name, sub[0] ? sub : 0);
			continue;
		}
		{
			char t[2];

			t[0] = *p; t[1] = 0;
			asm_error("asm: unexpected character %s", t);
			p++;
		}
	}
}

/* one statement (from p to e): [labels:] [mnemonic operands] */
static void asm_statement(struct asmbuf *b, const char *p, const char *e)
{
	char m[32];
	int n, i;

	for( ;; )	{
		const char *q;

		while( p < e && isspace((unsigned char) *p) ) p++;
		if( p == e ) return;
		q = p;
		if( *q == '@' ) q++;
		while( q < e && (isalnum((unsigned char) *q) || *q == '_') ) q++;
		if( q < e && *q == ':' && q > p + (*p == '@') )	{
			char t[160];
			const char *s = p + (*p == '@');

			n = (int) (q - s);
			if( n > 120 ) n = 120;
			i = sprintf(t, ".A%d_", asm_blockno);
			while( n-- > 0 )
				t[i++] = tolower((unsigned char) *s++);
			t[i] = 0;
			ab_puts(b, t);
			ab_puts(b, ":\n");
			p = q + 1;
			continue;
		}
		break;
	}
	for( n = 0; p < e && n < 31 && isalpha((unsigned char) *p); p++ )
		m[n++] = tolower((unsigned char) *p);
	m[n] = 0;
	for( i = 0; asm_mnem[i]; i++ )
		if( !strcmp(m, asm_mnem[i]) ) break;
	if( !asm_mnem[i] )	{
		asm_error("asm: unknown 8051 instruction \"%s\"", m);
		return;
	}
	ab_puts(b, "\t");
	ab_puts(b, m);
	while( p < e && isspace((unsigned char) *p) ) p++;
	if( p < e )	{
		ab_puts(b, " ");
		asm_operands(b, p, e);
	}
	ab_puts(b, "\n");
}

void CodeAsm(struct string *str, unsigned int lineno)
{
	struct asmbuf b;
	const char *p = str->s_str, *end = p + str->s_length;
	unsigned int save = dot.tk_lineno;
	int i;

	asm_nlabs = 0;
	if( !sfr_base )	{
		error("asm blocks are for the 8051 targets only");
		return;
	}
	b.s = 0; b.n = b.cap = 0;
	asm_err = 0;
	asm_blockno++;
	dot.tk_lineno = lineno;
	while( p < end )	{
		const char *e = p, *s;

		while( e < end && *e != '\n' ) e++;
		/* statements on the line: separated by ';' */
		for( s = p; s < e; )	{
			const char *t = s;

			while( t < e && *t != ';' ) t++;
			asm_statement(&b, s, t);
			s = t < e ? t + 1 : t;
		}
		if( e < end ) dot.tk_lineno++;
		p = e < end ? e + 1 : e;
	}
	dot.tk_lineno = save;
	if( !asm_err && b.n )	{
		C_ms_gto();
		C_mes_begin(ms_asm);
		C_scon(b.s, (arith) b.n);
		/* the labels it jumps to: so named, em_opt keeps them */
		for( i = 0; i < asm_nlabs; i++ )
			C_ilb(asm_labs[i]);
		C_mes_end();
	}
	asm_nlabs = 0;
	free(b.s);
}

/* ------------------------------------------------------------------ */
/* Turbo51 Assign(f, WriteProc): the procedure gets each character of  */
/* the text file f (libpc drv.c). One with a Char (or other word)      */
/* value parameter takes it as an argument; one without parameters     */
/* takes it in A, as under Turbo51: a thunk here puts it there.        */
/* ------------------------------------------------------------------ */

struct t51drv {
	struct t51drv *next;
	char *proc;		/* the procedure's EM name */
	char *thunk;		/* the thunk's */
};
static struct t51drv *t51drvs;

/* 0: not a driver; 1: takes the character as an argument; 2: in A */
int T51DriverKind(struct def *df)
{
	struct paramlist *pr;

	if( !(df->df_kind & D_PROCEDURE) )
		return 0;
	pr = ParamList(df->df_type);
	if( !pr )
		return 2;
	if( pr->next || IsVarParam(pr) || pr->par_def->df_type->tp_size != word_size
	    || !(BaseType(pr->par_def->df_type)->tp_fund & T_ORDINAL) )
		return 0;
	return 1;
}

/* the EM name of the routine to give the runtime for df */
char *T51DriverName(struct def *df)
{
	struct t51drv *d;
	char *pn = t51_procname(df);

	if( T51DriverKind(df) == 1 )
		return pn;
	for( d = t51drvs; d; d = d->next )
		if( !strcmp(d->proc, pn) )
			return d->thunk;
	d = (struct t51drv *) malloc(sizeof(*d));
	if( !d ) fatal("out of memory");
	d->proc = pn;
	d->thunk = malloc(strlen(pn) + 8);
	if( !d->thunk ) fatal("out of memory");
	sprintf(d->thunk, "_t51d_%s", pn);
	d->next = t51drvs;
	t51drvs = d;
	C_inp(d->thunk);
	return d->thunk;
}

/* ------------------------------------------------------------------ */
/* Turbo51 "absolute Forward": a unit's variable that the program puts  */
/* at an address ("Unit.Var: T absolute P3.4"). Units are compiled      */
/* apart, so the unit reads and writes it through t51f_<name>_get and   */
/* _put (desig.c), which the binding program defines.                   */
/* ------------------------------------------------------------------ */

struct t51fwd {
	struct t51fwd *next;
	struct def *df;
};
static struct t51fwd *t51fwds;

char *T51FwdName(struct def *df, const char *op)
{
	const char *n = df->df_idf->id_text;
	char *s = malloc(strlen(n) + strlen(op) + 8);

	if( !s ) fatal("out of memory");
	sprintf(s, "t51f_%s_%s", n, op);
	return s;
}

void T51BindForward(struct def *df, arith addr, int bit)
{
	struct t51fwd *f = (struct t51fwd *) malloc(sizeof(*f));

	if( !f ) fatal("out of memory");
	df->var_abs = bit >= 0 ? VA_ABSBIT : VA_ABSBYTE;
	df->var_absaddr = addr;
	df->var_bit = bit >= 0 ? bit : 0;
	f->df = df;
	f->next = t51fwds;
	t51fwds = f;
}

static void t51_addr(arith a)
{
	if( pointer_size == word_size ) C_loc(a);
	else C_ldc(a);
}

static void T51EmitForwards(void)
{
	struct t51fwd *f;
	extern label text_label;

	for( f = t51fwds; f; f = f->next )	{
		struct def *df = f->df;
		char *get = T51FwdName(df, "get"), *put = T51FwdName(df, "put");
		arith mask = (arith) 1 << df->var_bit;

		C_exp(get);
		C_pro_narg(get);
		t51_addr(df->var_absaddr);
		C_loi((arith) 1);
		if( df->var_abs == VA_ABSBIT )	{
			C_loc(mask);
			C_and(word_size);
			C_tne();
		}
		{
			/* the address for asm in the unit (asm_name), as an
			 * absolute symbol */
			arith d = asm_direct(df);
			char t[160];

			if( d >= 0 )	{
				if( df->var_abs == VA_ABSBIT )
					d = (d & 0xf8) == d ? d + df->var_bit : -1;
				if( d >= 0 )	{
					sprintf(t, ".define _t51a_%s\n_t51a_%s = %ld\n",
						df->df_idf->id_text, df->df_idf->id_text, (long) d);
					C_mes_begin(ms_asm);
					C_scon(t, (arith) strlen(t));
					C_mes_end();
				}
			}
		}
		C_ret(word_size);
		C_end((arith) 0);

		C_exp(put);
		C_pro_narg(put);
		C_ms_par(word_size);
		if( df->var_abs == VA_ABSBIT )	{
			label clr, done;

			text_label = 0;
			clr = ++text_label;
			done = ++text_label;
			C_lol((arith) 0);
			C_zeq(clr);
			BitRMW(df->var_absaddr, mask, 1);
			C_bra(done);
			C_df_ilb(clr);
			BitRMW(df->var_absaddr, mask, 0);
			C_df_ilb(done);
		}
		else	{
			C_lol((arith) 0);
			t51_addr(df->var_absaddr);
			C_sti((arith) 1);
		}
		C_ret((arith) 0);
		C_end((arith) 0);
	}
}

/* at the end of the module: absolute Forward bindings, driver thunks */
extern int t51_no_xfl, t51_real_files, n_imported_units;
int std_files_were_used(void);

/* Use a separate procedure name so the backend does not alias the stack
 * entry to its generated register entries. */
static void T51AsmEntries(char *name, char *assembly)
{
	C_exp(name);
	C_pro_narg(name);
	C_ms_par(word_size);
	C_ms_gto();
	C_mes_begin(ms_asm);
	C_scon(assembly, (arith) strlen(assembly));
	C_mes_end();
	C_ret((arith) 0);
	C_end((arith) 0);
}

void T51EmitDrivers(void)
{
	struct t51drv *d;

	T51EmitForwards();
	if( t51_no_xfl )	{
		/* A -T main program ends through _exit (code.c HaltName):
		 * an empty _pcxfl in place of the library's (libpc xfl.c),
		 * which _outcpt installs for _hlt, so that the close of every
		 * file at the end is not linked */
		C_exp("_pcxfl");
		C_pro_narg("_pcxfl");
		C_ms_par((arith) 0);
		C_ret((arith) 0);
		C_end((arith) 0);
	}
	if( t51_no_xfl && !options['t'] )	{
		/* and _trp, the run-time errors of the library (file not
		 * open, negative width, ...): the program stops without a
		 * message, as under Turbo51, instead of through the EM trap
		 * (libpc trp.e) and its report */
		/* The stack entry already has the status where __exit
		 * expects it. Register callers pass the low byte in R6. */
		static char assembly[] =
			"\t.define __trp, .R2__trp, .R4__trp, .R6__trp\n"
			"\t.extern __exit, .exit\n"
			"__trp:\n\tljmp __exit\n"
			".R2__trp:\n.R4__trp:\n.R6__trp:\n"
			"\tmov a,r6\n\tljmp .exit\n";

		T51AsmEntries("_t51trap", assembly);
	}
	if( !t51drvs )
		return;
	for( d = t51drvs; d; d = d->next )	{
		/* called through a pointer (libpc drv.c, _dflush): the
		 * character is the argument on the EM stack, at .spl; to A,
		 * and on to the procedure, which returns to _dflush. No
		 * frame (mach/i51 be: bare, as it touches no local) */
		char *text = malloc(strlen(d->proc) + 96);

		if( !text ) fatal("out of memory");
		sprintf(text, "\tmov 0x82,.spl\n\tmov 0x83,.sph\n\tmovx a,@dptr\n"
			"\tljmp _%s\n", d->proc);
		C_pro_narg(d->thunk);
		C_ms_par(word_size);
		C_ms_gto();
		C_mes_begin(ms_asm);
		C_scon(text, (arith) strlen(text));
		C_mes_end();
		C_ret((arith) 0);
		C_end((arith) 0);
		free(text);
	}

	/* _flush as a call of _dflush, the driver-aware one (libpc drv.c):
	 * the library's plain _flush (flush.c) is then not linked, so
	 * that programs without drivers pay nothing for them. A -T main
	 * program whose only files are drivers (no INPUT or OUTPUT, no
	 * reset or rewrite, no units that might use them) calls _dflush1,
	 * which has no write() path. */
	{
		const char *target = t51_no_xfl && !t51_real_files && !std_files_were_used()
			&& !n_imported_units ? "__dflush1" : "__dflush";
		char assembly[256];

		snprintf(assembly, sizeof(assembly),
			"\t.define __flush, .R2__flush, .R4__flush, .R6__flush\n"
			"\t.extern %s, .R2%s\n"
			"__flush:\n\tljmp %s\n"
			".R2__flush:\n.R4__flush:\n.R6__flush:\n"
			"\tljmp .R2%s\n", target, target, target, target);
		T51AsmEntries("_t51flush", assembly);
	}
}

/* ------------------------------------------------------------------ */
/* Turbo51's byte-sized storage. On the 8051 targets (not -s, not -W) a */
/* Byte, Char, Boolean, ShortInt or small enumeration takes one byte    */
/* where it is stored: global variables, the elements of arrays and the */
/* fields of records (all packed), what a pointer or a var parameter    */
/* reaches. Values on the EM stack stay words; locals, value parameters */
/* and function results keep their words (little-endian: a byte access */
/* to one reaches its low byte).                                        */
/* ------------------------------------------------------------------ */

int T51Bytes(void)
{
	extern arith sfr_base;

	return sfr_base && !options['s'] && !options['W'];
}

int T51Narrow(struct type *tp)
{
	return T51Bytes() && tp && tp != error_type
		&& (tp->tp_fund & (T_ORDINAL | T_SET)) && !(tp->tp_fund & T_LONG)
		&& tp->tp_size == word_size && tp->tp_psize == 1;
}
