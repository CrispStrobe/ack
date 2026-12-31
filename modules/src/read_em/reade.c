/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*	This file is ment to be included in the file read_em.c.
	It contains the part that takes care of the reading of human readable
	EM-code.
*/

#include "warnings.h"
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <string.h>
#include <stdio.h>
#include "ack_string.h"

/* #define XXX_YYY	*//* only for early debugging */

#ifdef XXX_YYY
#define out(str)	(fwrite(stdout, 1, str, strlen(str)))
#else
#define out(s)
#endif

#define fit16i(x)	((x) >= -32768L && (x) <= 32767L)

#define HSIZE	256	/* Size of hashtable for mnemonics */
#define MAX_EXPR_DEPTH	256

static int hashtab[HSIZE];	/* The hashtable for mnemonics */
static int hash_initialized;

static int argnum;		/* Number of arguments */
static int expr_depth;

#define COMMENTSTARTER	';'

/* Forward declarations */
static void gettyp(int, struct e_arg *);
static int getexpr(int, struct e_arg *);

/* External definitions */
extern char em_mnem[][4];
extern char em_pseu[][4];

/* inithash, pre_hash, hash: Simple hashtable mechanism
*/
static int hash(char *s)
{
	unsigned int h = 0;

	while (*s) {
		h = (h << 1) + (unsigned char)*s++;
	}
	return (int)(h % HSIZE);
}

static void pre_hash(int i, char *s)
{
	int h;

	assert(i != 0);
	h = hash(s);

	for (;;) {
		h++;
		if (h >= HSIZE) h %= HSIZE;
		if (hashtab[h] == 0) {
			hashtab[h] = i;
			return;
		}
	}
	UNREACHABLE_CODE;
}



static void inithash(void)
{
	int i;

	if (hash_initialized)
		return;

	/* Enter instructions ... */
	for (i = sp_fmnem; i <= sp_lmnem; i++) {
		pre_hash(i, em_mnem[i - sp_fmnem]);
	}

	/* and pseudos ... */
	for (i = sp_fpseu; i <= sp_lpseu; i++) {
		pre_hash(i, em_pseu[i - sp_fpseu]);
	}
	hash_initialized = 1;
}

/* nospace: skip until we find a non-space character. Also skip
	comments.
*/
static int nospace(void)
{
	int c;

	do	c = getbyte();
	while (isspace(c) && c != '\n');

	if (c == COMMENTSTARTER) {
		do	c = getbyte();
		while (c != '\n' && c != EOF);
	}

	return c;
}

/* syntax: Put an error message in EM_error and skip to the end of the line
*/
static void syntax(char *s)
{
	int c;

	xerror(s);
	state = 0;
	while ((c = getbyte()) != '\n' && c != EOF) /* nothing */ ;
	ungetbyte(c);
}

/* checkeol: check that we have a complete line (except maybe for spaces)
*/
static void checkeol(void)
{
	int c = nospace();

	if (c != '\n') {
		if (!EM_error) {
			syntax("end of line expected");
			nospace();
		}
	}
}

/* getescape: read a '\' escape sequence
*/
static int getescape(void)
{
	int c, j, r;

	if ((c = getbyte()) >= '0' && c <= '7') { /* numeric escape */
		r = c - '0';

		for (j = 0; j < 2; j++) {
			if ((c = getbyte()) < '0' || c > '7') {
				ungetbyte(c);
				return r;
			}
			r <<= 3;
			r += c - '0';
		}

		return r;
	}

	switch(c) {
	case 'b':	return '\b';
	case 'f':	return '\f';
	case 'n':	return '\n';
	case 'r':	return '\r';
	case 't':	return '\t';
	}

	return c;
}

/* getname: Read a string of characters representing an identifier
*/
static int ensure_string_cap(struct string *s, size_t need)
{
	if (need > s->maxlen) {
		size_t cap = (need + 255U) & ~(size_t)255U;
		char *nbuf;

		if (cap < need || cap > (size_t)(INT_MAX - 256)) {
			syntax("string too long");
			return 0;
		}
		nbuf = s->str ? realloc(s->str, cap) : malloc(cap);
		if (!nbuf) {
			syntax("out of memory");
			return 0;
		}
		s->str = nbuf;
		s->maxlen = (unsigned int)cap;
	}
	return 1;
}

static struct string *getname(void)
{
	char *p;
	struct string *s;
	int c;

	s = &string;
	if (!ensure_string_cap(s, 256)) {
		return &empty_string;
	}
	p = s->str;
	c = getbyte();

	if (!(isalpha(c) || c == '_')) {
		ungetbyte(c);
		syntax("Letter expected");
		*p = '\0';
		s->length = 0;
		return s;
	}

	while (isalnum(c) || c == '_') {
		size_t df = (size_t)(p - s->str);
		if (df + 2 > s->maxlen) {
			if (!ensure_string_cap(s, df + 2)) {
				return &empty_string;
			}
			p = s->str + df;
		}
		*p++ = (char)c;
		c = getbyte();
	}

	ungetbyte(c);
	*p = '\0';
	s->length = (int)(p - s->str);
	return s;
}

/* getstring: read a string of characters between quotes
*/
static struct string *getstring(int isident)
{
	char *p;
	struct string *s;
	int c;
	static int termc;

	s = &string;
	if (!ensure_string_cap(s, 256)) {
		return &empty_string;
	}
	p = s->str;

	termc = getbyte();
	/* assert(termc == '"' || termc == '\''); */
	/* This assertion does not work. Compiler error messages.
	   The trouble lies in the ", it terminates the string
	   created in the assertion macro
	*/

	for (;;) {
		size_t df;

		if ((c = getbyte()) == '\n' || c == EOF) {
			ungetbyte(c);
			syntax("non-terminated string");
			break;
		}

		if (c == termc) {
			if (termc == '"') {
				df = (size_t)(p - s->str);
				if (df + 2 > s->maxlen) {
					if (!ensure_string_cap(s, df + 2)) {
						return &empty_string;
					}
					p = s->str + df;
				}
				*p++ = '\0';
			}
			break;
		}

		if (c == '\\') c = getescape();

		df = (size_t)(p - s->str);
		if (df + 3 > s->maxlen) {
			if (!ensure_string_cap(s, df + 3)) {
				return &empty_string;
			}
			p = s->str + df;
		}

		*p++ = (char)c;
	}
	*p = '\0';

	s->length = (int)(p - s->str);
	return s;
}




static int offsetted(int argtyp, arith *ap)
{
	int c;

	if ((c = nospace()) == '+' || c == '-') {
		struct e_arg dummy;

		gettyp(cst_ptyp, &dummy);
		if (EM_error) {
			*ap = 0;
			return sp_doff;
		}
		if (c == '-') {
			if (dummy.ema_cst == LONG_MIN) {
				syntax("arithmetic overflow");
				*ap = 0;
				return sp_doff;
			}
			*ap = -(dummy.ema_cst);
		}
		else *ap = dummy.ema_cst;
		return sp_doff;
	}
	else	*ap = 0;

	ungetbyte(c);
	return argtyp;
}

static int getnumber(int c, struct e_arg *ap)
{
	char str[256 + 1];
	char *p = str;
	int n;
	int expsign;
	int signed_number = c == '+' || c == '-';

	ap->ema_argtype = cst_ptyp;
	ap->ema_cst = 0;
	expsign = 0;

	if (c == '+' || c == '-') {
		if (c == '-') *p++ = (char)c;
		c = getbyte();
	}

	/* Soak up any whitespace (to allow "- 4" to be considered a number). */
	
	while (isspace(c))
		c = getbyte();
		
	/* Keep bare inf/nan (and infF8/nanF4) available as data labels.
	 * The readable writer puts an explicit sign before IEEE constants.
	 */
	if (signed_number && (c == 'i' || c == 'n')) {
		const char *special = c == 'i' ? "inf" : "nan";
		int i;

		for (i = 0; i < 3; i++) {
			if (c != special[i]) {
				ungetbyte(c);
				syntax("invalid floating constant");
				return sp_fcon;
			}
			*p++ = (char)c;
			c = getbyte();
		}
		n = sp_fcon;
		goto suffix;
	}

	if (! isdigit(c)) {
		ungetbyte(c);
		syntax("digit expected");
		return sp_cst4;
	}

	n = sp_cst4;

	for (;;) {
		if (p >= &(str[256])) {
			syntax("number too long");
			return sp_cst4;
		}

		*p++ = (char)c;

		if ((c = getbyte()) == '.' || c == 'e' || c == 'E') {
			expsign = c != '.';
			n = sp_fcon;
			continue;
		}

		if (expsign) {
			expsign = 0;
			if (c == '+' || c == '-') continue;
		}

		if (! isdigit(c)) break;
	}

suffix:
	ungetbyte(c);
	*p = '\0';
	c = nospace();

	if (n == sp_fcon && c != 'F') {
		ungetbyte(c);
		syntax("'F' expected");
		return n;
	}	

	if (c == 'I' || c == 'U' || c == 'F') {
		struct e_arg dummy;

		gettyp(cst_ptyp, &dummy);
		if (EM_error) {
			ap->ema_string = empty_str_buf;
			return sp_cst4;
		}
		if (dummy.ema_cst <= 0) {
			syntax("positive constant size expected");
			ap->ema_string = empty_str_buf;
			return sp_cst4;
		}
		if (!ensure_string_cap(&string, strlen(str) + 1)) {
			ap->ema_string = empty_str_buf;
			return sp_cst4;
		}
		strcpy(string.str, str);
		ap->ema_string = string.str;
		ap->ema_szoroff = dummy.ema_cst;

		switch(c) {
		case 'I':
			ap->ema_argtype = ico_ptyp;
			return sp_icon;
		case 'U':
			ap->ema_argtype = uco_ptyp;
			return sp_ucon;
		case 'F':
			ap->ema_argtype = fco_ptyp;
			return sp_fcon;
		}
		fatal("invalid EM constant type");
	}

	ungetbyte(c);
	errno = 0;
	ap->ema_cst = (arith) strtol(str, NULL, 10);
	if (errno == ERANGE) {
		syntax("constant out of range");
		ap->ema_cst = 0;
	}
	return sp_cst4;
}


static int getfactor(int c, struct e_arg *ap)
{
	if (c == '(') {
		if (expr_depth >= MAX_EXPR_DEPTH) {
			syntax("expression too deeply nested");
			return sp_cst4;
		}
		expr_depth++;
		if (getexpr(nospace(), ap) != sp_cst4) {
			if (!EM_error)
				syntax("expression expected");
		}
		else if (!EM_error && (c = nospace()) != ')') {
			ungetbyte(c);
			syntax("')' expected");
		}
		expr_depth--;
		return sp_cst4;
	}
	return getnumber(c, ap);
}

static int mul_arith(arith a, arith b, arith *out_val)
{
	int neg;
	unsigned long ua, ub, limit;

	if (a == 0 || b == 0) {
		*out_val = 0;
		return 1;
	}
	neg = (a < 0) != (b < 0);
	ua = a < 0 ? 0UL - (unsigned long)a : (unsigned long)a;
	ub = b < 0 ? 0UL - (unsigned long)b : (unsigned long)b;
	limit = neg ? (unsigned long)LONG_MAX + 1UL : (unsigned long)LONG_MAX;
	if (ua > limit / ub)
		return 0;
	if (neg)
		*out_val = (arith)(0UL - (ua * ub));
	else
		*out_val = (arith)(ua * ub);
	return 1;
}

static int getterm(int c, struct e_arg *ap)
{
	arith left;

	if ((c = getfactor(c, ap)) != sp_cst4) return c;
	if (EM_error) return sp_cst4;

	for (;;) {
		if ((c = nospace()) != '*' && c != '/' && c != '%') {
			ungetbyte(c);
			break;
		}

		left = ap->ema_cst;
		if (getfactor(nospace(), ap) != sp_cst4) {
			if (!EM_error)
				syntax("factor expected");
			break;
		}
		if (EM_error) break;

		if (c == '*') {
			if (!mul_arith(left, ap->ema_cst, &ap->ema_cst)) {
				syntax("arithmetic overflow");
				break;
			}
		}
		else if (ap->ema_cst == 0) {
			syntax("division by zero");
			break;
		}
		else if (left == LONG_MIN && ap->ema_cst == -1) {
			syntax("arithmetic overflow");
			break;
		}
		else if (c == '/') ap->ema_cst = left / ap->ema_cst;
		else	ap->ema_cst = left % ap->ema_cst;
	}
	return sp_cst4;
}

static int getexpr(int c, struct e_arg *ap)
{
	arith left;

	if ((c = getterm(c, ap)) != sp_cst4) return c;
	if (EM_error) return sp_cst4;

	for (;;) {
		if ((c = nospace()) != '+' && c != '-') {
			ungetbyte(c);
			break;
		}

		left = ap->ema_cst;
		if (getterm(nospace(), ap) != sp_cst4) {
			if (!EM_error)
				syntax("term expected");
			break;
		}
		if (EM_error) break;

		if (c == '+') {
			if ((ap->ema_cst > 0 && left > LONG_MAX - ap->ema_cst) ||
			    (ap->ema_cst < 0 && left < LONG_MIN - ap->ema_cst)) {
				syntax("arithmetic overflow");
				break;
			}
			ap->ema_cst = left + ap->ema_cst;
		}
		else {
			if ((ap->ema_cst < 0 && left > LONG_MAX + ap->ema_cst) ||
			    (ap->ema_cst > 0 && left < LONG_MIN + ap->ema_cst)) {
				syntax("arithmetic overflow");
				break;
			}
			ap->ema_cst = left - ap->ema_cst;
		}
	}
	return sp_cst4;
}

static label get15u(void)
{
	struct e_arg dummy;

	memset(&dummy, 0, sizeof(dummy));
	if (getnumber(getbyte(), &dummy) != sp_cst4) {
		if (!EM_error)
			syntax("integer expected");
		return 0;
	}
	if (EM_error)
		return 0;
	if (dummy.ema_cst < 0 || dummy.ema_cst > 32767) {
		syntax("label out of range");
		return 0;
	}
	return (label) (dummy.ema_cst);
}

static void gettyp(int typset, struct e_arg *ap)
{
	int c, t;
	int argtyp;

	ap->ema_argtype = 0;
	ap->ema_cst = 0;
	ap->ema_szoroff = 0;

	if ((c = nospace()) == '\n') {
		ungetbyte(c);
		out("newline\n");
		argtyp = sp_cend;
	}
	else if (isdigit(c) || c == '+' || c == '-' || c == '(') {
		out("expr\n");
		argtyp = getexpr(c, ap);
		if (EM_error) return;
		if (argtyp == sp_cst4 && fit16i(ap->ema_cst)) argtyp = sp_cst2;
	}
	else if (isalpha(c) || c == '_') {
		out("name\n");
		ungetbyte(c);
		ap->ema_dnam = getname()->str;
		if (EM_error) return;
		ap->ema_argtype = sof_ptyp;
		argtyp = offsetted(sp_dnam, &(ap->ema_szoroff));
		if (EM_error) return;
	}
	else if (c == '.') {
		out(".label\n");
		ap->ema_dlb = get15u();
		if (EM_error) return;
		ap->ema_argtype = nof_ptyp;
		argtyp = offsetted(sp_dlb2, &(ap->ema_szoroff));
		if (EM_error) return;
	}
	else if (c == '*') {
		out("*label\n");
		ap->ema_ilb = get15u();
		if (EM_error) return;
		ap->ema_argtype = ilb_ptyp;
		argtyp = sp_ilb2;
	}
	else if (c == '$') {
		out("$name\n");
		ap->ema_pnam = getname()->str;
		if (EM_error) return;
		ap->ema_argtype = pro_ptyp;
		argtyp = sp_pnam;
	}
	else if (c == '"' || c == '\'') {
		struct string *s;

		out("string\n");
		ungetbyte(c);
		s = getstring(0);
		if (EM_error) return;
		ap->ema_string = s->str;
		ap->ema_szoroff = s->length;	
		ap->ema_argtype = str_ptyp;
		argtyp = sp_scon;
	}
	else if (c == '?') {
		out("?\n");
		argtyp = sp_cend;
		ap->ema_argtype = 0;
	}
	else {
		/* c != '\n', so "ungetbyte" not neccesary */
		syntax("operand expected");
		return;
	}

	t = argtyp - sp_fspec;
	assert(t >= 0 && t < 16);
	if ((typset & (1 << t)) == 0) {
		syntax("Bad argument type");
		return;
	}

	if (argtyp == sp_cend) {
		ap->ema_argtype = 0;
	}
}

static void getarg(int typset, struct e_arg *ap)
{
	int c;

	if (argnum != 1) {
		if ((c = nospace()) != ',') {
			if (c != '\n') {
				syntax("comma expected");
				return;
			}
			ungetbyte(c);
		}
	}
	argnum++;
	gettyp(typset, ap);
}

/* getmnem: We found the start of either an instruction or a pseudo.
	get the rest of it
*/
static void getmnem(int c, struct e_instr *p)
{
	int h;
	int i;
	struct string *s;

	ungetbyte(c);
	s = getname();
	if (EM_error) return;
	h = hash(s->str);

	for (;;) {
		h++;
		if (h >= HSIZE) h %= HSIZE;
		if ((i = hashtab[h]) == 0) {
			syntax("bad mnemonic");
			return;
		}
		else if (i <= sp_lmnem) {
			assert(i >= sp_fmnem);
			if (strcmp(s->str, em_mnem[i - sp_fmnem]) != 0) {
				continue;
			}
			p->em_type = EM_MNEM;
			p->em_opcode = i;
			break;
		}
		assert(i <= sp_lpseu && i >= sp_fpseu);
		if (strcmp(s->str, em_pseu[i - sp_fpseu]) != 0) {
			continue;
		}
		if (i == ps_mes) {
			p->em_type = EM_STARTMES;
			break;
		}
		p->em_opcode = i;
		p->em_type = EM_PSEU;
		break;
	}
}

static void line_line(void)
{
	static char filebuf[256 + 1];
	struct e_arg dummy;
	size_t len;

	gettyp(ptyp(sp_cst2), &dummy);
	if (EM_error) return;
	EM_lineno = (unsigned int)dummy.ema_cst;
	gettyp(str_ptyp, &dummy);
	if (EM_error) return;
	len = dummy.ema_szoroff > 0 ? (size_t)dummy.ema_szoroff : 0;
	if (len >= sizeof(filebuf)) {
		syntax("filename too long");
		return;
	}
	if (len > 0)
		memcpy(filebuf, dummy.ema_string, len);
	filebuf[len] = '\0';
	EM_filename = filebuf;
}

static void getlabel(int c, struct e_instr *p)
{

	ungetbyte(c);
	gettyp(lab_ptyp|ptyp(sp_cst2), &(p->em_arg));
	if (EM_error) {
		checkeol();
		return;
	}
	switch(p->em_argtype) {
	case cst_ptyp:
		if (p->em_cst < 0 || p->em_cst > 32767) {
			syntax("label out of range");
			checkeol();
			return;
		}
		p->em_type = EM_DEFILB;
		p->em_argtype = ilb_ptyp;
		p->em_ilb = (label)p->em_cst;
		break;
	case sof_ptyp:
		p->em_type = EM_DEFDNAM;
		break;
	case nof_ptyp:
		p->em_type = EM_DEFDLB;
		break;
	}
	checkeol();
}

static void gethead(struct e_instr *p)
{
	int c;

	argnum = 1;
	expr_depth = 0;
	for (;;) {	
		EM_lineno++;
		c = getbyte();
		if (c == COMMENTSTARTER) {
			do	c = getbyte();
			while (c != '\n' && c != EOF);
		}
		if (c == EOF) {
			p->em_type = EM_EOF;
			return;
		}
		if (c == '\n') continue;
		if (isspace(c)) {
			c = nospace();
			if (isalpha(c) || c == '_') {
				getmnem(c, p);
				return;
			}
			ungetbyte(c);
		}
		else if (c == '#') line_line();
		else {
			getlabel(c, p);
			return;
		}
		checkeol();
		if (p->em_type == EM_ERROR || p->em_type == EM_FATAL) return;
	}
	UNREACHABLE_CODE;
}
