/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*	This file must be included in the file "read_emk.c".
	It takes care of the reading of compact EM code.
*/

#include <ctype.h>

static struct string *getstring(int isident);

/* get16, get32: read a signed constant
*/
static int get16(void)
{
	int l_byte, h_byte;
	unsigned int u;

	l_byte = getbyte();
	if (l_byte == EOF) {
		xfatal("Unexpected EOF");
		return 0;
	}
	h_byte = getbyte();
	if (h_byte == EOF) {
		xfatal("Unexpected EOF");
		return 0;
	}
	u = (unsigned int)l_byte | ((unsigned int)h_byte << 8);
	return (u >= 0x8000U) ? (int)u - 0x10000 : (int)u;
}

static arith get32(void)
{
	int b0, b1, b2, b3;
	uint32_t u;

	b0 = getbyte();
	b1 = getbyte();
	b2 = getbyte();
	b3 = getbyte();
	if (b0 == EOF || b1 == EOF || b2 == EOF || b3 == EOF) {
		xfatal("Unexpected EOF");
		return 0;
	}
	u = (uint32_t)b0
	  | ((uint32_t)b1 << 8)
	  | ((uint32_t)b2 << 16)
	  | ((uint32_t)b3 << 24);
	if (u >= 0x80000000U)
		return -(arith)(0x7FFFFFFFU - (u - 0x80000000U)) - 1;
	return (arith)u;
}

/* getarg : read an argument of any type, and check it against "typset"
   before parsing nested operands. Put result in "ap".
*/
static void getarg(int typset, struct e_arg *ap)
{
	int i = getbyte();
	int tag;

	ap->ema_argtype = 0;
	ap->ema_cst = 0;
	ap->ema_szoroff = 0;

	if (i == EOF) {
		xfatal("Unexpected EOF");
		return;
	}

	if (i >= sp_fcst0 && i < sp_fcst0 + sp_ncst0) {
		tag = sp_cst2;
	}
	else {
		if (i < sp_fspec || i >= sp_fspec + sp_nspec) {
			xerror("Illegal byte");
			return;
		}
		tag = i;
	}

	if ((typset & (1 << (tag - sp_fspec))) == 0) {
		xerror("Bad argument type");
		return;
	}

	switch(i) {
	default:
		/* Compact inline small constant in [sp_fcst0, sp_fcst0 + sp_ncst0). */
		ap->ema_cst = i - sp_zcst0;
		ap->ema_argtype = cst_ptyp;
		break;

	case sp_cend:
		ap->ema_argtype = 0;
		break;

	case sp_dlb1:	/* Numeric data label encoded in one byte */
	{
		int b = getbyte();

		if (b == EOF) {
			xfatal("Unexpected EOF");
			return;
		}
		ap->ema_dlb = (label)b;
		ap->ema_szoroff = 0;
		ap->ema_argtype = nof_ptyp;
		break;
	}

	case sp_dlb2:	/* Numeric data label encoded in two bytes */
	{
		int v = get16();

		if (EM_error) return;
		if (v < 0 || v > 32767) {
			xerror("Illegal data label");
			return;
		}
		ap->ema_dlb = (label)v;
		ap->ema_szoroff = 0;
		ap->ema_argtype = nof_ptyp;
		break;
	}

	case sp_ilb1:	/* Instruction label encoded in one byte */
	{
		int b = getbyte();

		if (b == EOF) {
			xfatal("Unexpected EOF");
			return;
		}
		ap->ema_ilb = (label)b;
		ap->ema_argtype = ilb_ptyp;
		break;
	}

	case sp_ilb2:	/* Instruction label encoded in two bytes */
	{
		int v = get16();

		if (EM_error) return;
		if (v < 0 || v > 32767) {
			xerror("Illegal instruction label");
			return;
		}
		ap->ema_ilb = (label)v;
		ap->ema_argtype = ilb_ptyp;
		break;
	}

	case sp_cst2:	/* A cst encoded in two bytes */
		ap->ema_cst = get16();
		if (EM_error) return;
		ap->ema_argtype = cst_ptyp;
		break;

	case sp_cst4:	/* A cst encoded in four bytes */
		ap->ema_cst = get32();
		if (EM_error) return;
		ap->ema_argtype = cst_ptyp;
		break;

	case sp_pnam:	/* A procedure name */
	{
		struct string *p;

		p = getstring(1);
		ap->ema_pnam = p->str;
		ap->ema_argtype = pro_ptyp;
		break;
	}

	case sp_dnam:	/* A Non-numeric data label */
	{
		struct string *p;

		p = getstring(1);
		ap->ema_dnam = p->str;
		ap->ema_szoroff = 0;
		ap->ema_argtype = sof_ptyp;
		break;
	}

	case sp_doff:	/* A data label + offset */
	{
		struct e_arg dummy;

		getarg(lab_ptyp, ap);
		if (EM_error) return;
		getarg(cst_ptyp, &dummy);
		if (EM_error) return;
		ap->ema_szoroff = dummy.ema_cst;
		break;
	}

	case sp_icon:	/* An integer constant */
	case sp_ucon:	/* An unsigned constant */
	case sp_fcon:	/* A floating constant */
	{
		struct string *p;

		getarg(cst_ptyp, ap);
		if (EM_error) return;
		if (ap->ema_cst <= 0) {
			xerror("Illegal constant size");
			return;
		}
		ap->ema_szoroff = ap->ema_cst;
		p = getstring(0);
		if (EM_error) return;
		ap->ema_argtype = ptyp(i);
		ap->ema_string = p->str;
		break;
	}

	case sp_scon:	/* A string constant */
	{
		struct string *p;

		p = getstring(0);
		ap->ema_argtype = str_ptyp;
		ap->ema_string = p->str;
		ap->ema_szoroff = p->length;
		break;
	}
	}
}

#ifdef CHECKING
/* checkident: check that a string indeed represents an identifier
*/
static int checkident(struct string *s)
{
	char *p;
	int n;
	unsigned char ch;

	if (s->length <= 0) {
		return 0;
	}
	p = s->str;
	ch = (unsigned char)*p;
	if (ch >= 128 || (!isalpha(ch) && ch != '_')) {
		return 0;
	}
	p++;
	for (n = s->length; --n > 0; p++) {
		ch = (unsigned char)*p;
		if (ch >= 128 || (!isalnum(ch) && ch != '_')) {
			return 0;
		}
	}
	return 1;
}
#endif /* CHECKING */

/* getstring: read a string from the input
*/
/*ARGSUSED*/
static struct string *getstring(int isident)
{
	char *p;
	int n;
	struct string *s = &string;
	struct e_arg dummy;

	getarg(cst_ptyp, &dummy);
	if (EM_error) {
		return &empty_string;
	}
	if (dummy.ema_cst < 0) {
		xfatal("Negative length in string");
		return &empty_string;
	}
	if (dummy.ema_cst > (arith)(INT_MAX - 256)) {
		xfatal("String too long");
		return &empty_string;
	}
					/* Read length of string */
	n = (int)dummy.ema_cst;

	if ((unsigned int)n >= s->maxlen) {
		unsigned int need = ((unsigned int)n + 256U) & ~255U;
		char *nbuf;

		if (need <= (unsigned int)n) {
			xfatal("String too long");
			return &empty_string;
		}
		nbuf = s->str ? realloc(s->str, need) : malloc(need);
		if (!nbuf) {
			xfatal("Out of memory");
			return &empty_string;
		}
		s->str = nbuf;
		s->maxlen = need;
	}

	s->length = n;
	p = s->str;
	while (--n >= 0) {
		int c = getbyte();

		if (c == EOF) {
			xfatal("Unexpected EOF");
			*p = '\0';
			s->length = (int)(p - s->str);
			return s;
		}
		*p++ = (char)c;
	}
	*p++ = '\0';

#ifdef CHECKING
	if (isident) {
		if (!checkident(s) && !EM_error) {
			xerror("Illegal identifier");
		}
	}
#endif /* CHECKING */
	return s;
}

/* gethead: read the start of an EM-line
*/
static void gethead(struct e_instr *p)
{
	int i;

	EM_lineno++;

	if ((i = getbyte()) <= sp_lmnem && i >= sp_fmnem) {
		/* A mnemonic */
		p->em_type = EM_MNEM;
		p->em_opcode = i;
		return;
	}

	if (i <= sp_lpseu && i >= sp_fpseu) {	/* A pseudo */
		if (i == ps_mes) {
			p->em_type = EM_STARTMES;
		}
		else	p->em_type = EM_PSEU;
		p->em_opcode = i;
		return;
	}

	if (i < sp_filb0+sp_nilb0 && i >= sp_filb0) {	/* Instruction label */
		p->em_type = EM_DEFILB;
		p->em_argtype = ilb_ptyp;
		p->em_ilb = i - sp_filb0;
		return;
	}

	switch(i) {
	case sp_ilb1:	/* Instruction label */
	{
		int b = getbyte();

		if (b == EOF) {
			xfatal("Unexpected EOF");
			return;
		}
		p->em_type = EM_DEFILB;
		p->em_argtype = ilb_ptyp;
		p->em_ilb = (label)b;
		break;
	}

	case sp_ilb2:	/* Instruction label */
	{
		int v = get16();

		if (EM_error) return;
		if (v < 0 || v > 32767) {
			xerror("Illegal instruction label definition");
			return;
		}
		p->em_type = EM_DEFILB;
		p->em_argtype = ilb_ptyp;
		p->em_ilb = (label)v;
		break;
	}

	case sp_dlb1:	/* Numeric data label */
	{
		int b = getbyte();

		if (b == EOF) {
			xfatal("Unexpected EOF");
			return;
		}
		p->em_type = EM_DEFDLB;
		p->em_argtype = nof_ptyp;
		p->em_dlb = (label)b;
		break;
	}

	case sp_dlb2:	/* Numeric data label */
	{
		int v = get16();

		if (EM_error) return;
		if (v < 0 || v > 32767) {
			xerror("Illegal data label definition");
			return;
		}
		p->em_type = EM_DEFDLB;
		p->em_argtype = nof_ptyp;
		p->em_dlb = (label)v;
		break;
	}

	case sp_dnam:	/* Non-numeric data label */
	{
		struct string *s;

		p->em_type = EM_DEFDNAM;
		p->em_argtype = sof_ptyp;
		if (!(s = getstring(1))) {
			p->em_dnam = "";
		}
		else	p->em_dnam = s->str;
		break;
	}		

	case EOF:	/* End of file */
		p->em_type = EM_EOF;
		return;

	default:
		xerror("Unknown opcode");
		break;
	}

	return;
}
