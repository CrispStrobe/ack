/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*	Read_em: a module to read either compact or human readable EM code.
 Exported are the following routines:
 EM_open() :	has a parameter representing either a pointer to a
 filename or a null pointer, indicating that input is
 from standard input. This routine initializes for
 reading.
 EM_getinstr() :	Delivers the next EM instruction in a format
 defined in <em_comp.h>.
 Imported are:
 The constants COMPACT (either defined or not defined) and
 CHECKING (again either defined or not defined),
 some routines from the system module. and the em_code module
 */

#include <limits.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "alloc.h"
#include "system.h"
#include "em_label.h"
#include "em_arith.h"
#include "em_pseu.h"
#include "em_spec.h"
#include "em_ptyp.h"
#include "em_comp.h"
#include "em_flag.h"
#include "em_mes.h"

/* Buffered input: text[0] is reserved for single-byte pushback. */

static FILE *fd;
static char text[BUFSIZ + 2];
static int sz;
static char *_ich;

#define getbyte()	(*_ich ? (*_ich++ & 0377) : _fill())
#define ungetbyte(uch)	do { if ((uch) >= 0 && _ich > text) *--_ich = (char)(uch); } while (0)
#define init_input()	do { sz = 0; text[0] = '\0'; text[1] = '\0'; _ich = &text[1]; } while (0)

static int _fill(void)
{
	if (_ich && _ich < &text[1 + sz])
		return _ich++, '\0';
	_ich = &text[1];
	sz = (int)fread(&text[1], 1, BUFSIZ, fd);
	if (sz > 0)
	{
		text[1 + sz] = '\0';
		return (*_ich++ & 0377);
	}
	else
	{
		sz = 0;
		text[1] = '\0';
		return EOF;
	}
}

static struct e_instr *emhead; /* Where we put the head */
static struct e_instr aheads[3];
static int ahead;

static struct string
{
	int length;
	unsigned int maxlen;
	char *str;
} string;

static char empty_str_buf[1] = "";
static struct string empty_string = { 0, 0, empty_str_buf };

static int state; /* What state are we in? */
#define CON	01		/* Reading a CON */
#define ROM	02		/* Reading a ROM */
#define MES	03		/* Reading a MES */
#define PSEUMASK 03

static int EM_initialized; /* EM_open called? */

static const unsigned long wordmask[] =
{ /* allowed bits in a word */
0x00000000UL, 0x000000FFUL, 0x0000FFFFUL, 0x00000000UL, 0xFFFFFFFFUL };

static int wsize, psize; /* word size and pointer size */

static int valid_em_size(arith v)
{
	return v == 1 || v == 2 || v == 4 || v == 8;
}

#ifdef CHECKING
static char *argrange = "Argument range error";
#define check(expr) do { if (!(expr) && !EM_error) EM_error = argrange; } while (0)
#else /* not CHECKING */
#define check(x)	do {} while (0)
#endif /* CHECKING */

/* Error handling
 */

static void xerror(char *s)
{
	if (emhead && emhead->em_type != EM_FATAL)
		emhead->em_type = EM_ERROR;
	if (!EM_error)
		EM_error = s;
}

#ifdef COMPACT
static void xfatal(char *s)
{
	if (emhead)
		emhead->em_type = EM_FATAL;
	if (!EM_error) EM_error = s;
}

#include "readk.c"
#else /* not COMPACT */
#include "reade.c"
#endif /* COMPACT */

/* EM_open: Open input file, get magic word if COMPACT.
 */
EXPORT int EM_open(char *filename)
{
	if (EM_initialized)
	{
		EM_error = "EM_open already called";
		return 0;
	}

	if (filename)
	{
		fd = fopen(filename, "rb");
		if (fd == NULL)
		{
			EM_error = "Could not open input file";
			return 0;
		}
	}
	else
	{
		fd = stdin;
		sys_setbinarymode(stdin);
	}
	EM_filename = filename;
	EM_error = 0;
	EM_lineno = 0;
	EM_wordsize = 0;
	EM_pointersize = 0;
	emhead = 0;
	state = 0;
	ahead = 0;
	wsize = 0;
	psize = 0;
	init_input();

#ifdef COMPACT
	{
		int magic = get16();
		if (EM_error || magic != sp_magic)
		{
			if (filename)
			{
				fclose(fd);
				fd = stdin;
			}
			if (!EM_error)
				EM_error = "Illegal magic word";
			return 0;
		}
	}
#else /* not COMPACT */
	inithash(); /* initialize hashtable */
#endif /* COMPACT */

	EM_initialized = 1;
	return 1;
}

/* EM_close: Close input file
 */
EXPORT void EM_close(void)
{

	if (fd != stdin)
	{
		fclose(fd);
		fd = stdin;
	}
	EM_initialized = 0;
}

/* startmes: handle the start of a message. The only important thing here
 is to get the wordsize and pointer size, and remember that they
 have already been read, not only to check that they are not specified
 again, but also to deliver the arguments on next calls to EM_getinstr.
 This is indicated by the variable "argp".
 */
static void startmes(struct e_instr *p)
{

	getarg(cst_ptyp, &(p->em_arg));
	if (EM_error)
		return;
	state = MES;

	if (p->em_cst == ms_emx)
	{
		struct e_instr w_arg, p_arg;

		memset(&w_arg, 0, sizeof(w_arg));
		memset(&p_arg, 0, sizeof(p_arg));

		getarg(cst_ptyp, &(w_arg.em_arg));
		if (EM_error)
			return;
		if (!valid_em_size(w_arg.em_cst))
		{
			xerror("Illegal wordsize in ms_emx");
			return;
		}
		if (wsize && w_arg.em_cst != wsize && !EM_error)
		{
			EM_error = "Different wordsize in duplicate ms_emx";
		}
		wsize = (int)w_arg.em_cst;
		EM_wordsize = wsize;
		w_arg.em_type = EM_MESARG;

		getarg(cst_ptyp, &(p_arg.em_arg));
		if (EM_error)
			return;
		if (!valid_em_size(p_arg.em_cst))
		{
			xerror("Illegal pointersize in ms_emx");
			return;
		}
		if (psize && p_arg.em_cst != psize && !EM_error)
		{
			EM_error = "Different pointersize in duplicate ms_emx";
		}
		psize = (int)p_arg.em_cst;
		EM_pointersize = psize;
		p_arg.em_type = EM_MESARG;

		aheads[ahead++] = w_arg;
		aheads[ahead++] = p_arg;
	}
}

/* EM_getinstr: read an "EM_line"
 */
EXPORT int EM_getinstr(struct e_instr *p)
{

	EM_error = 0;
	if (ahead)
	{
		int i;

		ahead--;
		*p = aheads[0];
		for (i = 0; i < ahead; i++)
			aheads[i] = aheads[i + 1];
		return 1;
	}
	emhead = p;
	memset(p, 0, sizeof(*p));
#ifdef CHECKING
	if (!EM_initialized)
	{
		EM_error = "Initialization not done";
		p->em_type = EM_FATAL;
		return 0;
	}
#endif /* CHECKING */

	if (!state)
	{ /* All clear, get a new line */
		gethead(p);
		switch (p->em_type)
		{
		case EM_EOF:
			return EM_error == 0;
		case EM_MNEM:
		{
			int i, j;
			extern char em_flag[];
			extern short em_ptyp[];

			j = em_flag[p->em_opcode - sp_fmnem] & EM_PAR;
			i = em_ptyp[j];
			if (j == PAR_NO)
			{ /* No arguments */
				p->em_argtype = 0;
			}
#ifndef COMPACT
			if (j == PAR_B)
				i = ptyp(sp_ilb2);
#endif /* COMPACT */
			if (j != PAR_NO)
				getarg(i, &(p->em_arg));
#ifndef COMPACT
			if (j == PAR_B && !EM_error)
			{
				p->em_cst = p->em_ilb;
				p->em_argtype = cst_ptyp;
			}
#endif /* COMPACT */
			/* range checking
			 */
#ifdef CHECKING
			if (!EM_error && wsize > 0 && wsize <= 4 && psize > 0 && psize <= 4
					&& wordmask[wsize] && wordmask[psize])
				switch (j)
				{
				case PAR_B:
					check(p->em_cst <= 32767);
					/* Fall through */
				case PAR_N:
					check(p->em_cst >= 0);
					break;
				case PAR_G:
					if (p->em_argtype != cst_ptyp)
					{
						break;
					}
					check(p->em_cst >= 0);
					/* Fall through */
				case PAR_F:
					/* ??? not in original em_decode or em_encode */
				case PAR_L:
				{
					unsigned long m = p->em_cst >= 0
						? (unsigned long)p->em_cst
						: 0UL - (unsigned long)p->em_cst;

					/* Check that the number fits in a pointer */
					check((m & ~wordmask[psize]) == 0);
					break;
				}
				case PAR_W:
					if (p->em_argtype == 0)
					{
						p->em_cst = 0;
						break;
					}
					check(p->em_cst >= 0 && ((unsigned long)p->em_cst & ~wordmask[wsize]) == 0);
					/* Fall through */
				case PAR_S:
					check(p->em_cst > 0);
					/* Fall through */
				case PAR_Z:
					check((p->em_cst >= 0) && (p->em_cst % wsize == 0));
					break;
				case PAR_O:
					check(
							(p->em_cst > 0) && ( (p->em_cst % wsize == 0) || (wsize % p->em_cst == 0)));
					break;
				case PAR_R:
					check((p->em_cst >= 0) && (p->em_cst <= 2));
					break;
				}
#endif /* CHECKING */
#ifndef COMPACT
			checkeol();
#endif /* COMPACT */
		}
			break;
		case EM_PSEU:
			/* handle a pseudo, read possible arguments. CON's and
			 ROM's are handled especially: Only one argument is
			 read, and a mark is set that an argument list of
			 type ROM or CON is in process
			 */
		{
			struct e_arg dummy;

			memset(&dummy, 0, sizeof(dummy));
			switch (p->em_opcode)
			{
			case ps_bss:
			case ps_hol:
				getarg(cst_ptyp, &dummy);
				if (EM_error)
					break;
				if (dummy.ema_cst < 0)
				{
					xerror("Negative hol/bss size");
					break;
				}
				EM_holsize = dummy.ema_cst;
				getarg(par_ptyp, &(p->em_arg));
				if (EM_error)
					break;
				getarg(cst_ptyp, &dummy);
				if (EM_error)
					break;
				if (dummy.ema_cst != 1 && dummy.ema_cst != 0)
				{
					xerror("Third argument of hol/bss not 0/1");
					break;
				}
				EM_holinit = (int)dummy.ema_cst;
				break;
			case ps_exa:
			case ps_ina:
				getarg(lab_ptyp, &(p->em_arg));
				break;
			case ps_exp:
			case ps_inp:
				getarg(pro_ptyp, &(p->em_arg));
				break;
			case ps_exc:
				getarg(cst_ptyp, &dummy);
				if (EM_error)
					break;
				p->em_exc1 = dummy.ema_cst;
				getarg(cst_ptyp, &dummy);
				if (EM_error)
					break;
				p->em_exc2 = dummy.ema_cst;
				break;
			case ps_pro:
				getarg(pro_ptyp, &(p->em_arg));
				if (EM_error)
					break;
				getarg(cst_ptyp | ptyp(sp_cend), &dummy);
				if (EM_error)
					break;
				if (dummy.ema_argtype == 0)
				{
					p->em_nlocals = -1;
				}
				else if (dummy.ema_cst < 0)
				{
					xerror("Negative number of locals in pro");
				}
				else
					p->em_nlocals = dummy.ema_cst;
				break;
			case ps_end:
				getarg(cst_ptyp | ptyp(sp_cend), &(p->em_arg));
				break;
			case ps_con:
				getarg(val_ptyp, &(p->em_arg));
				if (!EM_error)
					state |= CON;
				break;
			case ps_rom:
				getarg(val_ptyp, &(p->em_arg));
				if (!EM_error)
					state |= ROM;
				break;
			default:
				xerror("Bad pseudo");
				break;
			}
		}
#ifndef COMPACT
			if (p->em_opcode != ps_con && p->em_opcode != ps_rom)
			{
				checkeol();
			}
#endif /* COMPACT */
			break;
		case EM_STARTMES:
			startmes(p);
			break;
		}
		if (!wsize && !EM_error)
		{
			wsize = 2;
			psize = 2;
			EM_error = "EM code should start with mes 2";
		}
		return EM_error == 0;
	}

	/* Here, we are in a state reading arguments */
	getarg(any_ptyp, &(p->em_arg));
	if (EM_error)
	{
		return 0;
	}
	if (p->em_argtype == 0)
	{ /* No more arguments */
#ifndef COMPACT
		checkeol();
#endif
		if (state == MES)
		{
			state = 0;
			p->em_type = EM_ENDMES;
			return EM_error == 0;
		}
		/* Here, we have to get the next instruction */
		state = 0;
		return EM_getinstr(p);
	}

	/* Here, there was an argument */
	if (state == MES)
	{
		p->em_type = EM_MESARG;
		return EM_error == 0;
	}
	p->em_type = EM_PSEU;
	if (state == CON)
		p->em_opcode = ps_con;
	else
		p->em_opcode = ps_rom;
	return EM_error == 0;
}
