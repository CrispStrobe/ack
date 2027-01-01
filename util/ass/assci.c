/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

#include <stdint.h>
#include <limits.h>
#include <stdbool.h>
#include "ass00.h"
#include "assex.h"
#include "assci.h"
#include "asscm.h"
#include "assrl.h"
#include <em_initializer.h>
#include <em_mes.h>
#include <em_pseu.h>
#include <em_ptyp.h>

/*
 * read compact code and fill in tables
 */

static int tabval;
static cons_t argval;

static int oksizes; /* MES EMX,.,. seen */

static enum m_type { CON, ROM, HOLBSS } memtype;
static int valtype; /* Transfer of type information between
 valsize, inpseudo and putval
 */

/* Forward declarations
 * Yes, there is a better way to reorder to avoid these forward
 * declarations, but its complex to do, so we use the lazy way
 */
static int getarg(int);
static cons_t getint(void);
static glob_t* getlab(int);
static char* getdig(char*, unsigned int);
static void make_string(unsigned int);
static void getstring(void);
static void inident(void);
static char* inproname(void);
static int needed(void);
static cons_t valsize(void);
static void setline(void);
static void inpseudo(int);
static void compact_line(void);
static cons_t maxval(int);
static void setsizes(void);
static void exchange(int, int);
static void doinsert(line_t*, int, int);
static void putval(void);
static void chkstart(void);
static void typealign(enum m_type);
static void sizealign(cons_t);
static void extconst(cons_t);
static void extbss(cons_t);
static void extloc(locl_t*);
static void extglob(glob_t*, cons_t);
static void extpro(proc_t*);
static void extstring(void);
static void extxcon(int);
static void extvcon(int);
static void add_databytes(uint64_t);

static int table3(int i)
{

	switch (i)
	{
		case sp_ilb1:
			tabval = get8();
			break;
		case sp_dlb1:
			make_string(get8());
			i = sp_dnam;
			break;
		case sp_dlb2:
			tabval = get16();
			if (tabval < 0)
			{
				error("illegal data label .%d", tabval);
				tabval = 0;
			}
			make_string(tabval);
			i = sp_dnam;
			break;
		case sp_cst2:
			argval = get16();
			break;
		case sp_ilb2:
			tabval = get16();
			if (tabval < 0)
			{
				error("illegal instruction label %d", tabval);
				tabval = 0;
			}
			i = sp_ilb1;
			break;
		case sp_cst4:
			i = sp_cst2;
			argval = get32();
			break;
		case sp_cst8:
			if (wide_mode)
				fatal("EM44W does not support compact 8-byte operands");
			break;
		case sp_dnam:
		case sp_pnam:
			inident();
			break;
		case sp_scon:
			getstring();
			break;
		case sp_doff:
			getarg(sym_ptyp);
			getarg(cst_ptyp);
			break;
		case sp_icon:
		case sp_ucon:
		case sp_fcon:
			getarg(cst_ptyp);
			consiz = argval;
			if (wide_mode && (consiz <= 0 || consiz > 8 || (i == sp_fcon && consiz != 4 && consiz != 8)))
				fatal("EM44W unsupported typed initializer size");
			if (consiz <= 0 || wordsize <= 0
			    || (consiz < wordsize ? wordsize % consiz != 0 : consiz % wordsize != 0))
			{
				fatal("illegal object size");
			}
			getstring();
			break;
	}
	return (i);
}

int get16(void)
{
	unsigned int l_byte, h_byte;
	uint16_t val;

	l_byte = get8();
	h_byte = get8();
	val = (uint16_t)(l_byte | (h_byte << 8));
	return (int)(int16_t)val;
}

int getu16(void)
{
	unsigned int l_byte, h_byte;

	l_byte = get8();
	h_byte = get8();
	return (int)(l_byte | (h_byte << 8));
}

cons_t get32(void)
{
	uint32_t l;

	l = (uint32_t)get8();
	l |= (uint32_t)get8() << 8;
	l |= (uint32_t)get8() << 16;
	l |= (uint32_t)get8() << 24;
	return (cons_t)(int32_t)l;
}

static int table1(void)
{
	int i;

	i = xget8();
	if (i < sp_fmnem + sp_nmnem && i >= sp_fmnem)
	{
		tabval = i - sp_fmnem;
		return (sp_fmnem);
	}
	if (i < sp_fpseu + sp_npseu && i >= sp_fpseu)
	{
		tabval = i;
		return (sp_fpseu);
	}
	if (i < sp_filb0 + sp_nilb0 && i >= sp_filb0)
	{
		tabval = i - sp_filb0;
		return (sp_ilb1);
	}
	return (table3(i));
}

static int table2(void)
{
	int i;

	i = get8();
	if (i < sp_fcst0 + sp_ncst0 && i >= sp_fcst0)
	{
		argval = i - sp_zcst0;
		return (sp_cst2);
	}
	return (table3(i));
}

/* Read argument of instruction */
static int getarg(int typset)
{
	int argtyp = table2();

	if (argtyp < sp_fspec || argtyp >= sp_fspec + sp_nspec || (typset & ptyp(argtyp)) == 0)
	{
		error("bad argument type %d", argtyp);
		ertrap();
	}
	return (argtyp);
}

static cons_t getint(void)
{
	getarg(cst_ptyp);
	return (argval);
}

static void skip_debug_message(void)
{
	int token;
	while ((token = get8()) != sp_cend)
	{
		if (token == sp_scon)
		{
			/* Debug descriptions are discarded and can be longer than identifiers. */
			cons_t length = getint();
			if (length < 0)
				fatal("negative debug string length");
			while (length-- > 0)
				get8();
		}
		else
			table3(token);
	}
}

static glob_t* getlab(int status)
{
	getarg(sym_ptyp);
	return (glo2lookup(string, status));
}

static char* getdig(char* str, unsigned int number)
{
	int remain;

	remain = number % 10;
	number /= 10;
	if (number)
		str = getdig(str, number);
	*str++ = '0' + remain;
	return str;
}

static void make_string(unsigned int n)
{
	string[0] = '.';
	*getdig(&string[1], n) = 0;
}

static void getstring(void)
{
	char* p;
	int n;

	getarg(cst_ptyp);
	if (argval < 0 || argval >= MAXSTRING - 1)
		fatal("string/identifier too long");
	strlngth = n = argval;
	p = string;
	while (--n >= 0)
		*p++ = get8();
	*p = 0;
}

static void inident(void)
{
	getstring();
}

static char* inproname(void)
{
	getarg(ptyp(sp_pnam));
	return (string);
}

static int needed(void)
{
	glob_t* g;
	proc_t* p;

	for (;;)
	{
		switch (table2())
		{
			case sp_dnam:
				if ((g = xglolookup(string, SEARCHING)) != NULL)
				{
					if ((g->g_status & DEF) != 0)
						continue;
				}
				else
					continue;
				break;
			case sp_pnam:
				p = searchproc(string, xprocs, oursize->n_xproc);
				if (p->p_name)
				{
					if ((p->p_status & DEF) != 0)
						continue;
				}
				else
					continue;
				break;
			default:
				error("Unexpected byte after ms_ext");
				/* fall through */
			case sp_cend:
				return false;
		}
		while (table2() != sp_cend)
			;
		return true;
	}
}

static cons_t valsize(void)
{
	switch (valtype = table2())
	{ /* valtype is used by putval and inpseudo */
		case sp_cst2:
			return wordsize;
		case sp_ilb1:
		case sp_dnam:
		case sp_doff:
		case sp_pnam:
			return ptrsize;
		case sp_scon:
			return strlngth;
		case sp_fcon:
		case sp_icon:
		case sp_ucon:
			return consiz;
		case sp_cend:
			return 0;
		default:
			fatal("value expected");
			return 0;
			UNREACHABLE_CODE;
	}
}

void newline(int type)
{
	line_t* n_lnp;

	if (type > VALLOW)
		type = VALLOW;
	n_lnp = lnp_cast getarea((unsigned)linesize[type]);
	n_lnp->l_next = pstate.s_fline;
	pstate.s_fline = n_lnp;
	n_lnp->type1 = type;
	n_lnp->opoff = NO_OFF;
}

static void setline(void)
{

	/* Get line numbers correct */

	if (pstate.s_fline && ctrunc(pstate.s_fline->instr_num) == sp_fpseu)
	{
		/* Already one present */
		pstate.s_fline->ad.ad_ln.ln_extra++;
	}
	else
	{
		newline(LINES);
		pstate.s_fline->instr_num = (char)sp_fpseu;
		pstate.s_fline->ad.ad_ln.ln_extra = 0;
		pstate.s_fline->ad.ad_ln.ln_first = line_num;
	}
}

static void inpseudo(int instr_no)
{
	cons_t cst;
	proc_t* prptr;
	cons_t objsize;
	cons_t par1, par2;
	char* pars;

	/*
	 * get operands of pseudo (if needed) and process it.
	 */

	switch (ctrunc(instr_no))
	{
		case ps_bss:
			chkstart();
			typealign(HOLBSS);
			cst = getint(); /* number of bytes */
			extbss(cst);
			break;
		case ps_hol:
			chkstart();
			align(wordsize);
			memtype = HOLBSS;
			holsize = getint();
			holbase = databytes;
			extbss(holsize);
			break;
		case ps_rom:
		case ps_con:
			chkstart();
			typealign(ctrunc(instr_no) == ps_rom ? ROM : CON);
			/* A zero-length string is still an initializer. Only the
			 * argument-list delimiter ends CON/ROM; leave no stray cend
			 * byte for the next instruction to misinterpret. */
			while ((objsize = valsize()) != 0 || valtype == sp_scon)
			{
				if (valtype != sp_scon)
					sizealign(objsize);
				add_databytes((uint64_t)objsize);
				putval();
			}
			break;
		case ps_end:
			prptr = pstate.s_curpro;
			if (prptr == prp_cast 0)
				fatal("unexpected END");
			if (!oksizes)
				fatal("missing size specification");
			proctab[prptr->p_num].pr_off = textbytes;
			if (procflag)
			{
				printf(
				    "%6lu\t%6lo\t%5d\t%-12s\t%s", textbytes, textbytes, prptr->p_num, prptr->p_name,
				    curfile);
				if (archmode)
					printf("(%.14s)", archhdr.ar_name);
				printf("\n");
			}
			par2 = proctab[prptr->p_num].pr_loc;
			if (getarg(cst_ptyp | ptyp(sp_cend)) == sp_cend)
			{
				if (par2 == -1)
				{
					fatal("size of local area unspecified");
				}
			}
			else
			{
				if (par2 != -1 && argval != par2)
				{
					fatal("inconsistent local area size");
				}
				proctab[prptr->p_num].pr_loc = argval;
			}
			if (wide_mode && (proctab[prptr->p_num].pr_loc < 0 || proctab[prptr->p_num].pr_loc % wordsize))
				fatal("EM44W local area size must be a nonnegative word multiple");
			setline();
			do_proc();
			break;
		case ps_mes:
			switch (int_cast getint())
			{
				case ms_err:
					error("module with error");
					ertrap();
					UNREACHABLE_CODE;
				case ms_emx:
					if (oksizes)
					{
						if (wordsize != getint())
						{
							fatal("Inconsistent word size");
						}
						if (ptrsize != getint())
						{
							fatal("Inconsistent pointer size");
						}
					}
					else
					{
						oksizes++;
						wordsize = getint();
						ptrsize = getint();
						if (wordsize != 2 && wordsize != 4)
						{
							fatal("Illegal word size");
						}
						if (wide_mode)
						{
							if (wordsize != 4 || ptrsize != 8)
								fatal("--wide requires 4/8 compact EM");
							if (LONG_MAX < INT64_MAX || INT_MAX < INT32_MAX)
								fatal("EM44W requires a host with 64-bit long and at least 32-bit int");
						}
						else if ((ptrsize != 2 && ptrsize != 4) || ptrsize < wordsize)
						{
							fatal("Illegal pointer size");
						}
						setsizes();
					}
					++mod_sizes;
					break;
				case ms_src:
					break;
				case ms_stb:
				case ms_std:
					skip_debug_message();
					return;
				case ms_flt:
					intflags |= 020;
					break; /*floats used*/
				case ms_ext:
					if (!needed())
					{
						eof_seen++;
						archskips++;
					}
					if (line_num > 2)
					{
						werror("mes ms_ext must be first or second pseudo");
					}
					return;
			}
			while (table2() != sp_cend)
				;
			break;
		case ps_exc:
			if (wide_mode)
				fatal("EM44W does not support exc");
			par1 = getint();
			par2 = getint();
			if (par1 < 0 || par2 < 0)
				fatal("negative exc argument");
			if (par1 == 0 || par2 == 0)
				break;
			if (pstate.s_curpro == prp_cast 0)
				fatal("exc outside procedure");
			if (par1 > INT_MAX || par2 > INT_MAX)
				fatal("Cannot perform exchange");
			exchange((int)par2, (int)par1);
			break;
		case ps_exa:
			getlab(EXTERNING);
			break;
		case ps_ina:
			getlab(INTERNING);
			break;
		case ps_pro:
			chkstart();
			initproc();
			pars = inproname();
			if (getarg(cst_ptyp | ptyp(sp_cend)) == sp_cend)
			{
				par2 = -1;
			}
			else
			{
				par2 = argval;
			}
			prptr = prolookup(pars, PRO_DEF);
			proctab[prptr->p_num].pr_loc = par2;
			pstate.s_curpro = prptr;
			break;
		case ps_inp:
			prptr = prolookup(inproname(), PRO_INT);
			break;
		case ps_exp:
			prptr = prolookup(inproname(), PRO_EXT);
			break;
		default:
			fatal("unknown pseudo");
	}
	if (!mod_sizes)
		fatal("Missing size specification");
	if (wide_mode)
		check_wide_image_size();
	else if (databytes > max_data_size())
		fatal("Maximum data area size exceeded");
}

/*
 * read one "line" of compact code.
 */
static void compact_line(void)
{
	int instr_no;

	curglosym = 0;
	switch (table1())
	{
		default:
			fatal("unknown byte at start of \"line\"");
			UNREACHABLE_CODE;
		case EOF:
			eof_seen++;
			while (pstate.s_prevstat != pst_cast 0)
			{
				error("missing end");
				do_proc();
			}
			return;
		case sp_fmnem:
			if (!oksizes)
				fatal("missing size specification");
			if (pstate.s_curpro == prp_cast 0)
			{
				error("instruction outside procedure");
			}
			instr_no = tabval;
			if ((em_flag[instr_no] & EM_PAR) == PAR_NO)
			{
				newline(MISSING);
				pstate.s_fline->instr_num = instr_no;
				return;
			}
			/*
			 * This instruction should have an opcode, so read it after
			 * this switch.
			 */
			break;
		case sp_dnam:
			chkstart();
			align(wordsize);
			curglosym = glo2lookup(string, DEFINING);
			curglosym->g_val.g_addr = (cons_t)databytes;
			lastglosym = curglosym;
			setline();
			line_num++;
			if (table1() != sp_fpseu)
				fatal("no pseudo after data label");
			/* fall through */
		case sp_fpseu:
			inpseudo(tabval);
			setline();
			return;
		case sp_ilb1:
			newline(LOCSYM);
			pstate.s_fline->ad.ad_lp = loclookup(tabval, DEFINING);
			pstate.s_fline->instr_num = (char)sp_ilb1;
			return;
	}

	/*
	 * Now process argument
	 */

	switch (table2())
	{
		default:
			fatal("unknown byte at start of argument");
			UNREACHABLE_CODE;
		case sp_cst2:
			if ((em_flag[instr_no] & EM_PAR) == PAR_B)
			{
				/* value indicates a label */
				newline(LOCSYM);
				pstate.s_fline->ad.ad_lp = loclookup((int)argval, OCCURRING);
			}
			else
			{
				if (argval >= VAL1(VALLOW) && argval <= VAL1(VALHIGH))
				{
					newline(VALLOW);
					pstate.s_fline->type1 = argval + VALMID;
				}
				else
				{
					newline(CONST);
					pstate.s_fline->ad.ad_i = argval;
					pstate.s_fline->type1 = CONST;
				}
			}
			break;
		case sp_ilb1:
			newline(LOCSYM);
			pstate.s_fline->ad.ad_lp = loclookup(tabval, OCCURRING);
			break;
		case sp_dnam:
			newline(GLOSYM);
			pstate.s_fline->ad.ad_gp = glo2lookup(string, OCCURRING);
			break;
		case sp_pnam:
			newline(PROCNAME);
			pstate.s_fline->ad.ad_pp = prolookup(string, PRO_OCC);
			break;
		case sp_cend:
			if ((em_flag[instr_no] & EM_PAR) != PAR_W)
			{
				fatal("missing operand");
			}
			newline(MISSING);
			break;
		case sp_doff:
			newline(GLOOFF);
			pstate.s_fline->ad.ad_df.df_i = argval;
			pstate.s_fline->ad.ad_df.df_gp = glo2lookup(string, OCCURRING);
			break;
	}
	pstate.s_fline->instr_num = instr_no;
	return;
}

void read_compact(void)
{
	init_module();
	pass = 1;
	eof_seen = 0;
	do
	{
		/* Line numbers and relaxation estimates still use legacy short fields. */
		if (wide_mode && line_num > SHRT_MAX - 2)
			fatal("EM44W module exceeds assembler line number range");
		compact_line();
		line_num++;
	} while (!eof_seen);
	if (wide_mode && !mod_sizes)
		fatal("Missing size specification");
	endproc(); /* Throw away unwanted garbage */
	if (mod_sizes)
		end_module();
	/* mod_sizes is only false for rejected library modules */
}

static cons_t maxval(int bits)
{
	/* find the maximum positive value,
	 * fitting in 'bits' bits AND
	 * fitting in a 'cons_t' .
	 */

	if (bits >= (int)(sizeof(cons_t) * CHAR_BIT - 1))
		return LONG_MAX;
	return ((unsigned long)1 << bits) - 1;
}

static void setsizes(void)
{
	maxadr = wide_mode ? (cons_t)UINT32_MAX : maxval(8 * ptrsize);
	maxint = maxval(8 * wordsize - 1);
	maxunsig = maxval(8 * wordsize);
	maxdint = maxval(2 * 8 * wordsize - 1);
	maxdunsig = maxval(2 * 8 * wordsize);
}

static void exchange(int p1, int p2)
{
	int size, line;
	line_t *t_lnp, *a_lnp, *b_lnp;

	/* Since the lines are linked backwards it is easy
	 * to count the number of lines backwards.
	 * Each instr counts for 1, each pseudo for ln_extra + 1.
	 * The line numbers in error messages etc. are INCORRECT
	 * If exc's are used.
	 */

	line = line_num;
	size = 0;
	newline(LINES);
	a_lnp = pstate.s_fline;
	a_lnp->instr_num = (char)sp_fpseu;
	a_lnp->ad.ad_ln.ln_first = line;
	a_lnp->ad.ad_ln.ln_extra = -1;
	for (; a_lnp; a_lnp = a_lnp->l_next)
	{
		line--;
		switch (ctrunc(a_lnp->instr_num))
		{
			case sp_fpseu:
				line = a_lnp->ad.ad_ln.ln_first;
				size += a_lnp->ad.ad_ln.ln_extra;
				break;
			case sp_ilb1:
				a_lnp->ad.ad_lp->l_min -= p2;
				break;
		}
		size++;
		if (size >= p1)
			break;
	}
	if ((size -= p1) > 0)
	{
		if (ctrunc(a_lnp->instr_num) != sp_fpseu)
		{
			fatal("EXC inconsistency");
		}
		doinsert(a_lnp, line, size - 1);
		a_lnp->ad.ad_ln.ln_extra -= size;
		size = 0;
	}
	else
	{
		if (a_lnp)
			doinsert(a_lnp, line, -1);
	}
	b_lnp = a_lnp;
	while (b_lnp)
	{
		b_lnp = b_lnp->l_next;
		if (!b_lnp)
			break;
		line--;
		switch (ctrunc(b_lnp->instr_num))
		{
			case sp_fpseu:
				size += b_lnp->ad.ad_ln.ln_extra;
				line = b_lnp->ad.ad_ln.ln_first;
				break;
			case sp_ilb1:
				b_lnp->ad.ad_lp->l_min += p1;
				break;
		}
		size++;
		if (size >= p2)
			break;
	}
	if (!b_lnp)
	{ /* if a_lnp==0, so is b_lnp */
		fatal("Cannot perform exchange");
	}
	if ((size -= p2) > 0)
	{
		if (ctrunc(b_lnp->instr_num) != sp_fpseu)
		{
			fatal("EXC inconsistency");
		}
		doinsert(b_lnp, line, size - 1);
		b_lnp->ad.ad_ln.ln_extra -= size;
	}
	else
	{
		doinsert(b_lnp, line, -1);
	}
	t_lnp = b_lnp->l_next;
	b_lnp->l_next = pstate.s_fline;
	pstate.s_fline = a_lnp->l_next;
	a_lnp->l_next = t_lnp;
}

static void doinsert(line_t* lnp, int first, int extra)
{
	/* Beware : s_fline will be clobbered and restored */
	line_t* t_lnp;

	t_lnp = pstate.s_fline;
	pstate.s_fline = lnp->l_next;
	newline(LINES);
	pstate.s_fline->instr_num = (char)sp_fpseu;
	pstate.s_fline->ad.ad_ln.ln_first = first;
	pstate.s_fline->ad.ad_ln.ln_extra = extra;
	lnp->l_next = pstate.s_fline;
	pstate.s_fline = t_lnp; /* restore */
}

static void putval(void)
{
	switch (valtype)
	{
		case sp_cst2:
			extconst(argval);
			return;
		case sp_ilb1:
			extloc(loclookup(tabval, OCCURRING));
			return;
		case sp_dnam:
			extglob(glo2lookup(string, OCCURRING), (cons_t)0);
			return;
		case sp_doff:
			extglob(glo2lookup(string, OCCURRING), argval);
			return;
		case sp_pnam:
			extpro(prolookup(string, PRO_OCC));
			return;
		case sp_scon:
			extstring();
			return;
		case sp_fcon:
			extxcon(DATA_FCON);
			return;
		case sp_icon:
			extvcon(DATA_ICON);
			return;
		case sp_ucon:
			extvcon(DATA_UCON);
			return;
		default:
			fatal("putval notreached");
			UNREACHABLE_CODE;
	}
}

uint64_t max_data_size(void)
{
	return ptrsize == 2 ? (uint64_t)UINT16_MAX : (uint64_t)UINT32_MAX;
}

static void add_databytes(uint64_t delta)
{
	uint64_t limit = max_data_size();

	if (delta > limit || databytes > limit - delta)
	{
		if (wide_mode)
			fatal("EM44W text plus initialized and uninitialized data exceeds 32-bit size limit");
		fatal("Maximum data area size exceeded");
	}
	databytes += delta;
	if (wide_mode)
		check_wide_image_size();
}

static void chkstart(void)
{
	static int absout = 0;
	int absolute_size = wide_mode ? 4 + ptrsize : ABSSIZE;

	if (absout)
		return;
	if (!oksizes)
		fatal("missing size specification");
	set_mode(DATA_CONST);
	extconst((cons_t)0);
	databytes = 0;
	add_databytes((uint64_t)wordsize);
	set_mode(DATA_REP);
	if (wordsize < absolute_size)
	{
		int factor = absolute_size / wordsize - 1;
		extadr((cons_t)factor);
		add_databytes((uint64_t)factor * (uint64_t)wordsize);
	}
	absout++;
	memtype = HOLBSS;
}

static void typealign(enum m_type new)
{
	if (memtype == new)
		return;
	align(wordsize);
	memtype = new;
}

static void sizealign(cons_t size)
{
	align(size > wordsize ? wordsize : (int)size);
}

void align(int size)
{
	if (size <= 0)
		fatal("illegal alignment size");
	while (databytes % (uint64_t)size)
	{
		add_databytes(1);
		set_mode(DATA_BYTES);
		ext8(0);
	}
}

static void extconst(cons_t n)
{
	set_mode(DATA_CONST);
	extword(n);
}

static void extbss(cons_t n)
{
	cons_t objsize, amount;
	cons_t sv_argval;
	int sv_tabval;

	if (n < 0)
		werror("negative bss/hol size");
	objsize = valsize();
	if (valtype == sp_cend)
	{
		werror("Unexpected end-of-line");
		return;
	}
	sv_tabval = tabval;
	sv_argval = argval;
	getarg(cst_ptyp);
	if (argval < 0 || argval > 1)
	{
		error("illegal last argument");
		ertrap();
	}
	if (n <= 0)
		return;
	if (objsize == 0 || n % objsize != 0)
	{
		error("BSS/HOL incompatible sizes");
		ertrap();
	}
	if (wide_mode && argval == 0 && n % wordsize)
		fatal("EM44W uninitialized BSS/HOL size must be a word multiple");
	if (argval == 1)
	{
		if (valtype != sp_scon)
			sizealign(objsize);
		/* Flush after any alignment padding so DATA_REP only repeats putval(). */
		set_mode(DATA_NUL);
		add_databytes((uint64_t)n);
		tabval = sv_tabval;
		argval = sv_argval;
		putval();
		amount = n / objsize;
		if (amount > 1 && valtype == sp_scon && strlngth > MAXBYTE)
			fatal("BSS/HOL string initializer too long to repeat");
		if (amount > 1)
		{
			set_mode(DATA_REP);
			extadr((uint64_t)(amount - 1));
		}
	}
	else
	{
		uint64_t words = ((uint64_t)n + (uint64_t)wordsize - 1) / (uint64_t)wordsize;
		align(wordsize);
		set_mode(DATA_NUL); /* flush descriptor */
		add_databytes(words * (uint64_t)wordsize);
		while (words > MAXBYTE)
		{
			set_mode(DATA_BSS);
			ext8(MAXBYTE);
			words -= MAXBYTE;
		}
		set_mode(DATA_BSS);
		ext8((int)words);
	}
}

static void extloc(locl_t* lbp)
{

	/*
	 * assemble a pointer constant from a local label.
	 * For example  con *1
	 */
	set_mode(DATA_IPTR);
	data_reloc(chp_cast lbp, dataoff, RELLOC);
	extadr((cons_t)0);
}

static void extglob(glob_t* agbp, cons_t off)
{
	glob_t* gbp;

	/*
	 * generate a word of data that is defined by a global symbol.
	 * Various relocation has to be prepared here in some cases
	 */
	gbp = agbp;
	set_mode(DATA_DPTR);
	if (gbp->g_status & DEF)
	{
		uint64_t addr = (uint64_t)gbp->g_val.g_addr + (uint64_t)off;
		if (wide_mode && addr > UINT32_MAX)
			fatal("EM44W data initializer address outside 32-bit image offsets");
		extadr(addr);
	}
	else
	{
		data_reloc(chp_cast gbp, dataoff, RELGLO);
		extadr(off);
	}
}

static void extpro(proc_t* aprp)
{
	/*
	 * generate a address that is defined by a procedure descriptor.
	 */
	if (wide_mode)
		fatal("EM44W does not support procedure initializers");
	consiz = ptrsize;
	set_mode(DATA_UCON);
	extarb((int)ptrsize, (long)(aprp->p_num));
}

static void extstring(void)
{
	char* s;
	int n;

	/*
	 * generate data for a string.
	 */
	for (n = strlngth, s = string; n--;)
	{
		set_mode(DATA_BYTES);
		ext8(*s++);
	}
	return;
}

static void extxcon(int header)
{
	char* s;
	int n;

	/*
	 * generate data for a floating constant initialized by a string.
	 */

	set_mode(header);
	s = string;
	for (n = strlngth; n--;)
	{
		if (*s == 0)
			error("Zero byte in initializer");
		ext8(*s++);
	}
	ext8(0);
	return;
}

static void extvcon(int header)
{
	uint64_t value;
	bool wide = consiz == 8 || wide_mode;

	if (!wide && consiz > 4)
		fatal("Size of initializer exceeds loader capability");

	/* Preserve the 64-bit loader's signed ICON range and diagnostics.
	 * Narrow ICONs can carry all the bits of an unsigned switch key. */
	enum em_decimal_status status = em_decimal(
	    string, strlngth, wide ? 8 : (int)consiz, header == DATA_UCON, wide, &value);
	if (status == EM_DECIMAL_INVALID)
		fatal(wide ? "Invalid 64-bit integer initializer" : "invalid integer initializer");
	if (status == EM_DECIMAL_RANGE)
		fatal(wide ? "64-bit integer initializer out of range" : "integer initializer out of range");

	if (consiz < 8)
	{
		if (wide_mode)
		{
			uint64_t limit = UINT64_C(1) << (8 * consiz - (header == DATA_ICON));
			/* Signed values below zero are represented modulo 2^64. */
			if (value >= limit && (header == DATA_UCON || value < UINT64_C(0) - limit))
				fatal("EM44W integer initializer out of range for declared size");
		}
		set_mode(header);
	}

	/* Eight-byte values use byte descriptors for older loaders. */
	for (int i = 0; i < consiz; i++)
	{
		if (consiz == 8)
			set_mode(DATA_BYTES);
		ext8((int)(value & UINT64_C(255)));
		value >>= 8;
	}
}
