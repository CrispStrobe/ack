/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */




/* This file contains the new lexical analizer */
typedef struct {
	char *name; 
	int token;
	int classvalue;
	int length;
} Key;

Key keywords [] ={
{"abs",		FUNCTION,	ABSSYM,		0},
{"and",		ANDSYM,		ANDSYM,		0},
{"asc",		FUNCTION,	ASCSYM,		0},
{"as",		 ASSYM,		0,		0},
{"atn",		FUNCTION,	ATNSYM,		0},
{"auto",		ILLEGAL,	0,		0},
{"base",		BASESYM,	0,		0},
{"call",		CALLSYM,	0,		0},
{"cdbl",		FUNCTION,	CDBLSYM,	0},
{"chain",	ILLEGAL,	0,		0},
{"chr",		FUNCTION,	CHRSYM,		0},
{"cint",		FUNCTION,	CINTSYM,	0},
{"clear",	CLEARSYM,	0,		0},
{"cload",	ILLEGAL,	0,		0},
{"close",	CLOSESYM,	0,		0},
{"common",	ILLEGAL,	0,		0},
{"cont",		ILLEGAL,	0,		0},
{"cos",		FUNCTION,	COSSYM,		0},
{"csrlin",	FUNCTION,	CSRLINSYM,	0},
{"csng",		FUNCTION,	CSNGSYM,	0},
{"csave",	ILLEGAL,	0,		0},
{"cvi",		FUNCTION,	CVISYM,		0},
{"cvs",		FUNCTION,	CVSSYM,		0},
{"cvd",		FUNCTION,	CVDSYM,		0},
{"data",		DATASYM,	0,		0},
{"date",		FUNCTION,	DATESYM,	0},
{"defint",	DEFINTSYM,	0,		0},
{"defsng",	DEFSNGSYM,	0,		0},
{"defdbl",	DEFDBLSYM,	0,		0},
{"defstr",	DEFSTRSYM,	0,		0},
{"def",		DEFSYM,		0,		0},
{"delete",	ILLEGAL,	0,		0},
{"dim",		DIMSYM,		0,		0},
{"edit",		ILLEGAL,	0,		0},
{"else",		ELSESYM,	0,		0},
{"end",		ENDSYM,		0,		0},
{"eof",		FUNCTION,	EOFSYM,		0},
{"eqv",		EQVSYM,		EQVSYM,		0},
{"erase",	ILLEGAL,	0,		0},
{"error",	ERRORSYM,	0,		0},
{"err",		ERRSYM,		0,		0},
{"erl",		ERLSYM,		0,		0},
{"exp",		FUNCTION,	EXPSYM,		0},
{"field",	FIELDSYM,	0,		0},
{"fix",		FUNCTION,	FIXSYM,		0},
{"for",		FORSYM,		0,		0},
{"fre",		FUNCTION,	FRESYM,		0},
{"get",		GETSYM,		0,		0},
{"gosub",	GOSUBSYM,	0,		0},
{"goto",		GOTOSYM,	0,		0},
{"hex",		FUNCTION,	HEXSYM,		0},
{"if",		IFSYM,		0,		0},
{"imp",		IMPSYM,		IMPSYM,		0},
{"inkey",	INKEYSYM,	0,		0},
{"input",	INPUTSYM,	0,		0},
{"inp",		FUNCTION,	INPSYM,		0},
{"instr",	FUNCTION,	INSTRSYM,	0},
{"int",		FUNCTION,	INTSYM,		0},
{"kill",		ILLEGAL,	0,		0},
{"lcase",	FUNCTION,	LCASESYM,	0},
{"left",		FUNCTION,	LEFTSYM,	0},
{"len",		FUNCTION,	LENSYM,		0},
{"let",		LETSYM,		0,		0},
{"line",		LINESYM,	0,		0},
{"list",		ILLEGAL,	0,		0},
{"llist",	ILLEGAL,	0,		0},
{"load",		ILLEGAL,	0,		0},
{"loc",		FUNCTION,	LOCSYM,		0},
{"log",		FUNCTION,	LOGSYM,		0},
{"lpos",		FUNCTION,	LPOSSYM,	0},
{"lprint",	ILLEGAL,	0,		0},
{"lset",		LSETSYM,	0,		0},
{"ltrim",	FUNCTION,	LTRIMSYM,	0},
{"merge",	ILLEGAL,	0,		0},
{"mid",		MIDSYM,		0,		0},
{"mki",		FUNCTION,	MKISYM,		0},
{"mks",		FUNCTION,	MKSSYM,		0},
{"mkd",		FUNCTION,	MKDSYM,		0},
{"mod",		MODSYM,		0,		0},
{"name",		ILLEGAL,	0,		0},
{"new",		ILLEGAL,	0,		0},
{"next",		NEXTSYM,	0,		0},
{"not",		NOTSYM,		0,		0},
{"null",		ILLEGAL,	0,		0},
{"on",		ONSYM,		0,		0},
{"oct",		FUNCTION,	OCTSYM,		0},
{"open",		OPENSYM,	0,		0},
{"option",	OPTIONSYM,	0,		0},
{"or",		ORSYM,		ORSYM,		0},
{"out",		FUNCTION,	OUTSYM,		0},
{"peek",		FUNCTION,	PEEKSYM,	0},
{"poke",		POKESYM,	0,		0},
{"print",	PRINTSYM,	0,		0},
{"pos",		FUNCTION,	POSSYM,		0},
{"put",		PUTSYM,		0,		0},
{"randomize",	RANDOMIZESYM,	0,		0},
{"read",		READSYM,	0,		0},
{"rem",		REMSYM,		0,		0},
{"renum",	ILLEGAL,	0,		0},
{"ren",		ILLEGAL,	0,		0},
{"restore",	RESTORESYM,	0,		0},
{"resume",	ILLEGAL,	0,		0},
{"return",	RETURNSYM,	0,		0},
{"right",	FUNCTION,	RIGHTSYM,	0},
{"rnd",		FUNCTION,	RNDSYM,		0},
{"rtrim",	FUNCTION,	RTRIMSYM,	0},
{"run",		ILLEGAL,	0,		0},
{"save",		ILLEGAL,	0,		0},
{"seg",		MIDSYM,		0,		0},
{"step",		STEPSYM,	0,		0},
{"sgn",		FUNCTION,	SGNSYM,		0},
{"sin",		FUNCTION,	SINSYM,		0},
{"space",	FUNCTION,	SPACESYM,	0},
{"spc",		FUNCTION,	SPCSYM,		0},
{"sqr",		FUNCTION,	SQRSYM,		0},
{"stop",		STOPSYM,	0,		0},
{"string",	FUNCTION,	STRINGSYM,	0},
{"str",		FUNCTION,	STRSYM,		0},
{"swap",		SWAPSYM,	0,		0},
{"tab",		FUNCTION,	TABSYM,		0},
{"tan",		FUNCTION,	TANSYM,		0},
{"then",		THENSYM,	0,		0},
{"timer",	FUNCTION,	TIMERSYM,	0},
{"time",		FUNCTION,	TIMESYM,	0},
{"to",		TOSYM,		0,		0},
{"tron",		TRONOFFSYM,	TRONSYM,	0},
{"troff",	TRONOFFSYM,	TROFFSYM,	0},
{"ucase",	FUNCTION,	UCASESYM,	0},
{"using",	USINGSYM,	0,		0},
{"usr",		FUNCTION,	USRSYM,		0},
{"val",		FUNCTION,	VALSYM,		0},
{"varptr",	FUNCTION,	VARPTRSYM,	0},
{"wait",		ILLEGAL,	0,		0},
{"while",	WHILESYM,	0,		0},
{"wend",		WENDSYM,	0,		0},
{"width",	ILLEGAL,	0,		0},
{"write",	WRITESYM,	0,		0},
{"xor",		XORSYM,		XORSYM,		0},
{0,		0,		0,		0}
};

/* Keyword index table */

int	kex[27];

/* Initialize the keyword table */
void fillkex(void)
{
	Key *k;
	int i;
	for(k=keywords;k->name;k++)
		k->length= strlen(k->name);
	k=keywords;
	for(i=0;k->name && i<='z'-'a';i++)
	{
		for(;k->name && *k->name<i+'a';k++);
		if ( *k->name!=i+'a') continue;
		kex[*k->name-'a']=k-keywords;
		for(;k->name && *k->name==i+'a';k++);
		kex[*(k-1)->name-'a'+1]=k-keywords;
	}
	if (debug)
	{
		for(i=0;i<27;i++)
		printf("%c:%d\n",'a'+i,kex[i]);
	}
}

#include <ctype.h>

/* Get each line separately into the buffer */
/* Lines too long are terminated and flagged illegal */

#define MAXLINELENGTH	8192

char	inputline[MAXLINELENGTH];	/* current source line */
char	*cptr;				/* next character to decode */
int	yylineno=0;			/* source line counter */

#define GETSBUFSIZE 1024

char fgets_buf[GETSBUFSIZE];



char *our_fgets(char* buffer, int n_char, FILE*  stream)
{
    /* Read one line or n_char */
    static int characters_left = 0;
    static char *internal_bufp = fgets_buf;
    char *external_bufp;

    external_bufp = buffer;  /* Moves through the external buffer */
    while ( 1 ) {
        if ( characters_left ) { /* There is still something buffered */
            if ( n_char > 1 ) { /* More characters have to be copied  */
                if ( *internal_bufp == '\n' ) {
                    *external_bufp++ = *internal_bufp++;
                    characters_left--;
                    *external_bufp = '\0';
                    return(buffer); /* One line is read */
                } else {
                    *external_bufp++ = *internal_bufp++;
                    characters_left--;
                    n_char--;  /* One character is copied */
                }
            } else { /* Enough characters read */
                *external_bufp = '\0';
                return(buffer);
            }
        } else { /* Read new block */
			characters_left = fread(fgets_buf, 1, GETSBUFSIZE, stream);
            internal_bufp = fgets_buf;
                /* Move pointer  back to the beginning */
            if ( characters_left <= 0 ) { /* Nothing read */
                if ( external_bufp == buffer ) {
                    *external_bufp = '\0';
                    return(0);  /* EOF */
                } else { /* Something was already copied */
                    *external_bufp = '\0';
                    return(buffer);
                }
            }
        }
    }
}

static int expect_lineno = 1;
static int seen_numbered_line = 0;
static int at_stmt_start = 0;
static int in_if_cond = 0;
static int in_print = 0;
static int in_using = 0;
static int in_dim = 0;
static int in_for = 0;
static int in_change = 0;
static int in_case = 0;
static int in_on = 0;
static int in_ongoto = 0;
static int paren_depth = 0;
static int prev_tok = 0;
static int pending_tok = 0;
int pending_array_dims = 1;
static int yylex_raw(void);
static char data_line_buf[MAXLINELENGTH * 2];

int getinputline(void)
{
	/* get next input line */
	size_t len;

	if ( our_fgets(inputline,MAXLINELENGTH,yyin) == 0)
		return(false);
	yylineno ++;
	inputline[MAXLINELENGTH-1]=0;
	{
		/* DOS/CP/M Ctrl-Z (0x1A) marks end of text file */
		char *cz = strchr(inputline, 0x1a);
		if (cz)
		{
			*cz = '\0';
			if (cz == inputline)
				return(false);
		}
	}
	len = strlen(inputline);
	if ( strchr(inputline,'\n') == 0) {
		if (len >= MAXLINELENGTH - 1)
			error("source line too long");
		else {
			inputline[len] = '\n';
			inputline[len + 1] = '\0';
		}
	}
	if ( listing)
		fprintf(stderr, "%s", inputline);
	cptr= inputline;
	expect_lineno = 1;
	at_stmt_start = 0;
	in_if_cond = 0;
	in_print = 0;
	in_using = 0;
	in_dim = 0;
	in_for = 0;
	in_change = 0;
	in_case = 0;
	paren_depth = 0;
	prev_tok = 0;
	pending_tok = 0;
	return(true);
}





int typechar(void)
{
	switch(*cptr)
	{
	case '$':
		cptr++; return( STRINGTYPE);
	case '%':
		cptr++; return( INTTYPE);
	case '!':
		cptr++; return( FLOATTYPE);
	case '#':
		cptr++; return( DOUBLETYPE);
	}
	return(0);
}


/* symbols in Microsoft are significant for the first 40 characters */
#define SIGNIFICANT 40
char name[SIGNIFICANT+3];

extern int deftype[128];

/* Skip the remainder of an ignored/unsupported statement up to ':' or '\n',
 * respecting double-quoted string literals.
 */
static void skip_to_stmt_end(void)
{
	int in_str = 0;

	while (*cptr && *cptr != '\n')
	{
		if (*cptr == '"')
			in_str = !in_str;
		else if (!in_str && *cptr == ':')
			break;
		cptr++;
	}
}

/* Scan a DATA statement's raw comma-separated items into data_line_buf,
 * normalizing unquoted multi-word strings and empty items so _datint/_datflt/_datstr
 * can parse them without yylex() mis-tokenizing embedded keywords or spaces.
 */
static int is_data_number(const char *s, size_t len)
{
	size_t i = 0;
	int digits = 0;

	if (len == 0)
		return 0;
	if (s[i] == '+' || s[i] == '-')
		i++;
	while (i < len && isdigit((unsigned char)s[i]))
	{
		digits++;
		i++;
	}
	if (i < len && s[i] == '.')
	{
		i++;
		while (i < len && isdigit((unsigned char)s[i]))
		{
			digits++;
			i++;
		}
	}
	if (!digits)
		return 0;
	if (i < len && (s[i] == 'e' || s[i] == 'E' || s[i] == 'd' || s[i] == 'D'))
	{
		size_t edig = 0;
		i++;
		if (i < len && (s[i] == '+' || s[i] == '-'))
			i++;
		while (i < len && isdigit((unsigned char)s[i]))
		{
			edig++;
			i++;
		}
		if (!edig)
			return 0;
	}
	if (i < len && (s[i] == '%' || s[i] == '!' || s[i] == '#'))
		i++;
	return i == len;
}

static void scan_data_stmt(void)
{
	char *out = data_line_buf;
	char *end = data_line_buf + sizeof(data_line_buf) - 8;
	int first_item = 1;

	while (*cptr && *cptr != '\n' && *cptr != '\r' && *cptr != 0x1a && *cptr != ':')
	{
		char *start, *stop;
		size_t len;

		while (*cptr == ' ' || *cptr == '\t')
			cptr++;
		if (!first_item && out < end)
			*out++ = ',';
		first_item = 0;

		if (*cptr == '"')
		{
			cptr++;
			if (out < end) *out++ = '"';
			while (*cptr && *cptr != '"' && *cptr != '\n' && *cptr != '\r' && *cptr != 0x1a)
			{
				if (out < end) *out++ = *cptr;
				cptr++;
			}
			if (*cptr == '"')
				cptr++;
			if (out < end) *out++ = '"';
			while (*cptr == ' ' || *cptr == '\t')
				cptr++;
			if (*cptr == ',')
				cptr++;
			continue;
		}

		start = cptr;
		while (*cptr && *cptr != ',' && *cptr != ':' && *cptr != '\n' && *cptr != '\r' && *cptr != 0x1a)
			cptr++;
		stop = cptr;
		while (stop > start && (stop[-1] == ' ' || stop[-1] == '\t'))
			stop--;
		len = (size_t)(stop - start);

		if (len == 0)
		{
			if (out + 2 < end) { *out++ = '"'; *out++ = '"'; }
		}
		else if (is_data_number(start, len))
		{
			size_t j;
			for (j = 0; j < len && out < end; j++)
			{
				char ch = start[j];
				if (ch == '%' || ch == '!' || ch == '#')
					continue;
				if (ch == 'd' || ch == 'D')
					ch = 'e';
				*out++ = ch;
			}
		}
		else
		{
			size_t j;
			if (out < end) *out++ = '"';
			for (j = 0; j < len && out < end; j++)
				*out++ = (start[j] == '"') ? '\'' : start[j];
			if (out < end) *out++ = '"';
		}

		if (*cptr == ',')
		{
			cptr++;
			/* Handle trailing empty item after final comma */
			if (*cptr == '\n' || *cptr == '\r' || *cptr == 0 || *cptr == ':' || *cptr == 0x1a)
			{
				if (out + 3 < end) { *out++ = ','; *out++ = '"'; *out++ = '"'; }
				break;
			}
		}
	}
	*out = 0;
}

static int is_ident_tail(unsigned char ch)
{
	return isalnum(ch) || ch == '_' || ch == '$' || ch == '%' || ch == '!' || ch == '#';
}

/* Check if p points to a DEC BASIC-PLUS statement keyword (case-insensitive)
 * following a backslash separator.
 */
static int starts_stmt_keyword(const char *p)
{
	static const char *const stmts[] = {
		"audio", "beep", "bload", "bsave", "call", "circle", "clear",
		"close", "cls", "color", "common", "data", "defdbl", "defint",
		"defsng", "defstr", "def", "dim", "draw", "else", "end",
		"error", "exec", "fast", "field", "for", "get", "gosub",
		"goto", "go", "graphic", "graphics", "hbuff", "hcircle", "hcls",
		"hcolor", "hget", "hline", "hpaint", "hprint", "hput", "hreset",
		"hscreen", "hset", "hstat", "if", "input", "key", "let",
		"line", "linput", "locate", "lset",
		"mid", "motor", "next", "noextend", "on", "open", "option",
		"paint", "palette", "pclear", "pcls", "play", "plot", "pmode",
		"poke", "preset", "print", "pri", "pset", "put", "randomize",
		"random", "read", "rem", "restore", "return", "screen", "sound",
		"stop", "swap", "system", "troff", "tron", "view", "wend",
		"while", "width", "window", "write", 0
	};
	int k;

	while (*p == ' ' || *p == '\t')
		p++;
	if (*p == '\0' || *p == '\n' || *p == '\r' || *p == '\'' || *p == '\\' || *p == '?')
		return 1;
	for (k = 0; stmts[k]; k++)
	{
		const char *s = stmts[k];
		size_t n = strlen(s);
		size_t j;
		for (j = 0; j < n; j++)
		{
			if (tolower((unsigned char)p[j]) != (unsigned char)s[j])
				break;
		}
		if (j == n)
		{
			unsigned char after = (unsigned char)p[n];
			/* Allow tight classic syntax like \PRINT"HI", \NEXTI, \IFX=1, \GOTO10 */
			if (!isalpha(after) || strcmp(s, "print") == 0 || strcmp(s, "next") == 0
			    || strcmp(s, "for") == 0 || strcmp(s, "if") == 0
			    || strcmp(s, "goto") == 0 || strcmp(s, "gosub") == 0
			    || strcmp(s, "let") == 0 || strcmp(s, "read") == 0
			    || strcmp(s, "dim") == 0 || strcmp(s, "input") == 0
			    || strcmp(s, "return") == 0 || strcmp(s, "end") == 0
			    || strcmp(s, "stop") == 0 || strcmp(s, "rem") == 0)
				return 1;
		}
	}
	/* Outside IF conditions and parentheses, \ followed by an assignment
	 * target (e.g. \ X = 1 or \ A(I) = 2) is also a DEC statement separator.
	 */
	if (!in_if_cond && paren_depth == 0 && isalpha((unsigned char)*p))
	{
		const char *q = p;
		while (isalnum((unsigned char)*q) || *q == '_' || *q == '.')
			q++;
		if (*q == '$' || *q == '%' || *q == '!' || *q == '#')
			q++;
		while (*q == ' ' || *q == '\t')
			q++;
		if (*q == '(')
		{
			int d = 1;
			q++;
			while (*q && *q != '\n' && d > 0)
			{
				if (*q == '(') d++;
				else if (*q == ')') d--;
				q++;
			}
			while (*q == ' ' || *q == '\t')
				q++;
		}
		if (*q == '=')
			return 1;
	}
	return 0;
}

/* Match GW-BASIC display/hardware statements only at statement start when not
 * used as variable names (e.g. KEY$ = INKEY$ or COLOR = 3).
 */
static int match_gwbasic_stmt(void)
{
	static const char *const gw[] = {
		"audio", "beep", "bload", "bsave", "circle", "cls", "color",
		"common", "draw", "exec", "fast", "files", "flash", "graphic",
		"graphics", "hbuff", "hcircle", "hcls", "hcolor", "hget",
		"hline", "home", "hpaint", "hprint", "hput", "hreset", "hscreen",
		"hset", "hstat", "htab", "inverse", "key", "locate", "motor",
		"noextend", "normal", "out", "paint", "palette", "pclear",
		"pcls", "pcopy", "play", "plot", "pmode", "preset", "pset",
		"reset", "screen", "scroll", "set", "sleep", "sound", "view",
		"vtab", "window", 0
	};
	static const char *const ti_calls[] = {
		"accept", "char", "clear", "coinc", "color", "delsprite",
		"display", "distance", "err", "files", "gchar", "hchar",
		"honor", "init", "joyst", "key", "link", "load", "locate",
		"magnify", "motion", "pattern", "position", "say", "screen",
		"sound", "spget", "sprite", "vchar", "version", 0
	};
	int k;

	/* CoCo / TRS-80 spaceless CLS0..CLS8, CLS(expr), CLEAR550 */
	if (strncmp(cptr, "cls", 3) == 0 &&
	    (isdigit((unsigned char)cptr[3]) || cptr[3] == '('))
	{
		cptr += 3;
		skip_to_stmt_end();
		return ILLEGAL;
	}
	if (strncmp(cptr, "clear", 5) == 0 && isdigit((unsigned char)cptr[5]))
	{
		cptr += 5;
		skip_to_stmt_end();
		return ILLEGAL;
	}
	/* GW-BASIC SYSTEM exits the program */
	if (strncmp(cptr, "system", 6) == 0 && !is_ident_tail((unsigned char)cptr[6]))
	{
		char *p = cptr + 6;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 6;
			return STOPSYM;
		}
	}
	/* DEC / TI-99 LINPUT alias for LINE INPUT */
	if (strncmp(cptr, "linput", 6) == 0)
	{
		char *p = cptr + 6;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 6;
			pending_tok = INPUTSYM;
			return LINESYM;
		}
	}
	/* DEC BASIC-PLUS CHANGE A$ TO A1 / CHANGE A1 TO A$ */
	if (strncmp(cptr, "change", 6) == 0 && !is_ident_tail((unsigned char)cptr[6]))
	{
		char *p = cptr + 6;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 6;
			return CHANGESYM;
		}
	}
	/* ANSI Full BASIC / QBasic DO, LOOP, EXIT, ELSEIF, block ELSE, END IF/FUNCTION/SUB */
	if (strncmp(cptr, "do", 2) == 0 && !is_ident_tail((unsigned char)cptr[2]))
	{
		char *p = cptr + 2;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 2;
			return DOSYM;
		}
	}
	if (strncmp(cptr, "loop", 4) == 0 && !is_ident_tail((unsigned char)cptr[4]))
	{
		char *p = cptr + 4;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 4;
			return LOOPSYM;
		}
	}
	if (strncmp(cptr, "exit", 4) == 0 && !is_ident_tail((unsigned char)cptr[4]))
	{
		char *p = cptr + 4;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 4;
			return EXITSYM;
		}
	}
	if (strncmp(cptr, "elseif", 6) == 0 && !is_ident_tail((unsigned char)cptr[6]))
	{
		cptr += 6;
		return ELSEIFSYM;
	}
	if (block_if_depth > 0 && strncmp(cptr, "else", 4) == 0 && !is_ident_tail((unsigned char)cptr[4]))
	{
		char *p = cptr + 4;
		while (*p == ' ' || *p == '\t') p++;
		if (tolower((unsigned char)p[0]) == 'i' &&
		    tolower((unsigned char)p[1]) == 'f' &&
		    !is_ident_tail((unsigned char)p[2]))
		{
			cptr = p + 2;
			return ELSEIFSYM;
		}
		if (*p == '\n' || *p == '\r' || *p == '\0' || *p == '\'' || *p == '!' || *p == ':' ||
		    (tolower((unsigned char)p[0]) == 'r' && tolower((unsigned char)p[1]) == 'e' &&
		     tolower((unsigned char)p[2]) == 'm' && !is_ident_tail((unsigned char)p[3])))
		{
			cptr += 4;
			return BLOCKELSE;
		}
	}
	if (strncmp(cptr, "endif", 5) == 0 && !is_ident_tail((unsigned char)cptr[5]))
	{
		cptr += 5;
		return ENDIFSYM;
	}
	if (strncmp(cptr, "end", 3) == 0 && (cptr[3] == ' ' || cptr[3] == '\t'))
	{
		char *p = cptr + 3;
		while (*p == ' ' || *p == '\t') p++;
		if (tolower((unsigned char)p[0]) == 'i' &&
		    tolower((unsigned char)p[1]) == 'f' &&
		    !is_ident_tail((unsigned char)p[2]))
		{
			cptr = p + 2;
			return ENDIFSYM;
		}
		if (tolower((unsigned char)p[0]) == 'f' &&
		    tolower((unsigned char)p[1]) == 'u' &&
		    tolower((unsigned char)p[2]) == 'n' &&
		    tolower((unsigned char)p[3]) == 'c' &&
		    tolower((unsigned char)p[4]) == 't' &&
		    tolower((unsigned char)p[5]) == 'i' &&
		    tolower((unsigned char)p[6]) == 'o' &&
		    tolower((unsigned char)p[7]) == 'n' &&
		    !is_ident_tail((unsigned char)p[8]))
		{
			cptr = p + 8;
			return ENDFUNCSYM;
		}
		if (tolower((unsigned char)p[0]) == 's' &&
		    tolower((unsigned char)p[1]) == 'u' &&
		    tolower((unsigned char)p[2]) == 'b' &&
		    !is_ident_tail((unsigned char)p[3]))
		{
			cptr = p + 3;
			return ENDSUBSYM;
		}
		if (tolower((unsigned char)p[0]) == 's' &&
		    tolower((unsigned char)p[1]) == 'e' &&
		    tolower((unsigned char)p[2]) == 'l' &&
		    tolower((unsigned char)p[3]) == 'e' &&
		    tolower((unsigned char)p[4]) == 'c' &&
		    tolower((unsigned char)p[5]) == 't' &&
		    !is_ident_tail((unsigned char)p[6]))
		{
			cptr = p + 6;
			return ENDSELECTSYM;
		}
		if (tolower((unsigned char)p[0]) == 'd' &&
		    tolower((unsigned char)p[1]) == 'e' &&
		    tolower((unsigned char)p[2]) == 'f' &&
		    !is_ident_tail((unsigned char)p[3]))
		{
			cptr = p + 3;
			return ENDFUNCSYM;
		}
	}
	/* ANSI Full BASIC PROGRAM "name" / PROGRAM Ident header (no-op) */
	if (strncmp(cptr, "program", 7) == 0 && !is_ident_tail((unsigned char)cptr[7]))
	{
		char *p = cptr + 7;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 7;
			skip_to_stmt_end();
			return REMSYM;
		}
	}
	/* ANSI Full BASIC / QBasic SELECT CASE, CASE ELSE, CASE */
	if (strncmp(cptr, "select", 6) == 0 && (cptr[6] == ' ' || cptr[6] == '\t'))
	{
		char *p = cptr + 6;
		while (*p == ' ' || *p == '\t') p++;
		if (tolower((unsigned char)p[0]) == 'c' &&
		    tolower((unsigned char)p[1]) == 'a' &&
		    tolower((unsigned char)p[2]) == 's' &&
		    tolower((unsigned char)p[3]) == 'e' &&
		    !is_ident_tail((unsigned char)p[4]))
		{
			cptr = p + 4;
			return SELECTSYM;
		}
	}
	if (strncmp(cptr, "case", 4) == 0 && !is_ident_tail((unsigned char)cptr[4]))
	{
		char *p = cptr + 4;
		while (*p == ' ' || *p == '\t') p++;
		if (tolower((unsigned char)p[0]) == 'e' &&
		    tolower((unsigned char)p[1]) == 'l' &&
		    tolower((unsigned char)p[2]) == 's' &&
		    tolower((unsigned char)p[3]) == 'e' &&
		    !is_ident_tail((unsigned char)p[4]))
		{
			cptr = p + 4;
			return CASEELSESYM;
		}
		if (*p != '=' && *p != '(')
		{
			cptr += 4;
			return CASESYM;
		}
	}
	/* ANSI Full BASIC / QBasic DECLARE [EXTERNAL] FUNCTION|SUB name[, ...] */
	if (strncmp(cptr, "declare", 7) == 0 && !is_ident_tail((unsigned char)cptr[7]))
	{
		char *p = cptr + 7;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			int is_sub = -1;
			if (tolower((unsigned char)p[0]) == 'e' &&
			    tolower((unsigned char)p[1]) == 'x' &&
			    tolower((unsigned char)p[2]) == 't' &&
			    tolower((unsigned char)p[3]) == 'e' &&
			    tolower((unsigned char)p[4]) == 'r' &&
			    tolower((unsigned char)p[5]) == 'n' &&
			    tolower((unsigned char)p[6]) == 'a' &&
			    tolower((unsigned char)p[7]) == 'l' &&
			    !is_ident_tail((unsigned char)p[8]))
			{
				p += 8;
				while (*p == ' ' || *p == '\t') p++;
			}
			if (tolower((unsigned char)p[0]) == 'f' &&
			    tolower((unsigned char)p[1]) == 'u' &&
			    tolower((unsigned char)p[2]) == 'n' &&
			    tolower((unsigned char)p[3]) == 'c' &&
			    tolower((unsigned char)p[4]) == 't' &&
			    tolower((unsigned char)p[5]) == 'i' &&
			    tolower((unsigned char)p[6]) == 'o' &&
			    tolower((unsigned char)p[7]) == 'n' &&
			    !is_ident_tail((unsigned char)p[8]))
			{
				is_sub = 0;
				p += 8;
			}
			else if (tolower((unsigned char)p[0]) == 's' &&
			         tolower((unsigned char)p[1]) == 'u' &&
			         tolower((unsigned char)p[2]) == 'b' &&
			         !is_ident_tail((unsigned char)p[3]))
			{
				is_sub = 1;
				p += 3;
			}
			if (is_sub >= 0)
			{
				for (;;)
				{
					char fname[SIGNIFICANT + 4];
					int fi = 0, ft = 0;
					while (*p == ' ' || *p == '\t') p++;
					if (!isalpha((unsigned char)*p))
						break;
					while ((isalnum((unsigned char)*p) || *p == '_' || *p == '.') && fi < SIGNIFICANT)
						fname[fi++] = tolower((unsigned char)*p++);
					while (isalnum((unsigned char)*p) || *p == '_' || *p == '.') p++;
					if (*p == '$') { ft = STRINGTYPE; fname[fi++] = '$'; p++; }
					else if (*p == '%') { ft = INTTYPE; p++; }
					else if (*p == '!' || *p == '#') { ft = DOUBLETYPE; p++; }
					fname[fi] = 0;
					{
						Symbol *fs = srchsymbol(fname);
						if (ft) fs->symtype = ft;
						dclforwardfunc(fs, is_sub);
					}
					while (*p == ' ' || *p == '\t') p++;
					if (*p == '(')
					{
						int d = 1;
						p++;
						while (*p && *p != '\n' && d > 0)
						{
							if (*p == '(') d++;
							else if (*p == ')') d--;
							p++;
						}
						while (*p == ' ' || *p == '\t') p++;
					}
					if (*p != ',')
						break;
					p++;
				}
			}
			cptr = p;
			skip_to_stmt_end();
			return DECLARESYM;
		}
	}
	/* [EXTERNAL] FUNCTION / [EXTERNAL] SUB definitions */
	if (strncmp(cptr, "external", 8) == 0 && (cptr[8] == ' ' || cptr[8] == '\t'))
	{
		char *p = cptr + 8;
		while (*p == ' ' || *p == '\t') p++;
		if (tolower((unsigned char)p[0]) == 'f' &&
		    tolower((unsigned char)p[1]) == 'u' &&
		    tolower((unsigned char)p[2]) == 'n' &&
		    tolower((unsigned char)p[3]) == 'c' &&
		    tolower((unsigned char)p[4]) == 't' &&
		    tolower((unsigned char)p[5]) == 'i' &&
		    tolower((unsigned char)p[6]) == 'o' &&
		    tolower((unsigned char)p[7]) == 'n' &&
		    !is_ident_tail((unsigned char)p[8]))
		{
			cptr = p + 8;
			return FUNCDEFSYM;
		}
		if (tolower((unsigned char)p[0]) == 's' &&
		    tolower((unsigned char)p[1]) == 'u' &&
		    tolower((unsigned char)p[2]) == 'b' &&
		    !is_ident_tail((unsigned char)p[3]))
		{
			cptr = p + 3;
			return SUBDEFSYM;
		}
	}
	if (strncmp(cptr, "function", 8) == 0 && !is_ident_tail((unsigned char)cptr[8]))
	{
		char *p = cptr + 8;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 8;
			return FUNCDEFSYM;
		}
	}
	if (strncmp(cptr, "sub", 3) == 0 && !is_ident_tail((unsigned char)cptr[3]))
	{
		char *p = cptr + 3;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 3;
			return SUBDEFSYM;
		}
	}

	/* TI-99/4A hardware CALL CLEAR / HCHAR / VCHAR / SOUND / COLOR / ... */
	if (strncmp(cptr, "call", 4) == 0 && (cptr[4] == ' ' || cptr[4] == '\t'))
	{
		char *p = cptr + 4;
		while (*p == ' ' || *p == '\t') p++;
		for (k = 0; ti_calls[k]; k++)
		{
			const char *s = ti_calls[k];
			size_t n = strlen(s), j;
			for (j = 0; j < n; j++)
				if (tolower((unsigned char)p[j]) != (unsigned char)s[j])
					break;
			if (j == n && !is_ident_tail((unsigned char)p[n]))
			{
				cptr = p + n;
				skip_to_stmt_end();
				return ILLEGAL;
			}
		}
	}
	/* DEC BASIC-PLUS PRI abbreviation for PRINT */
	if (strncmp(cptr, "pri", 3) == 0 && !is_ident_tail((unsigned char)cptr[3]))
	{
		char *p = cptr + 3;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=' && *p != '(')
		{
			cptr += 3;
			return PRINTSYM;
		}
	}

	/* DEF SEG [= expr] and ANSI Full BASIC multiline DEF Name(params) ... END DEF */
	if (strncmp(cptr, "def", 3) == 0 && (cptr[3] == ' ' || cptr[3] == '\t'))
	{
		char *p = cptr + 3;
		while (*p == ' ' || *p == '\t') p++;
		if (tolower((unsigned char)p[0]) == 's' &&
		    tolower((unsigned char)p[1]) == 'e' &&
		    tolower((unsigned char)p[2]) == 'g' &&
		    !is_ident_tail((unsigned char)p[3]))
		{
			cptr = p + 3;
			skip_to_stmt_end();
			return ILLEGAL;
		}
		if (isalpha((unsigned char)*p) &&
		    !(tolower((unsigned char)p[0]) == 'u' &&
		      tolower((unsigned char)p[1]) == 's' &&
		      tolower((unsigned char)p[2]) == 'r' &&
		      !is_ident_tail((unsigned char)p[3])))
		{
			/* Check whether '=' appears on this line (single-line DEF FN = expr) */
			char *q = p;
			int has_eq = 0, in_str = 0;
			while (*q && *q != '\n' && *q != '\r' && *q != ':')
			{
				if (*q == '"') in_str = !in_str;
				else if (!in_str)
				{
					if (*q == '\'' || *q == '!') break;
					if (*q == '=') { has_eq = 1; break; }
				}
				q++;
			}
			if (!has_eq)
			{
				cptr += 3;
				return FUNCDEFSYM;
			}
		}
	}
	/* GW-BASIC graphics LINE (x1,y1)-(x2,y2), c (not LINE INPUT or LINE #n) */
	if (strncmp(cptr, "line", 4) == 0 && !is_ident_tail((unsigned char)cptr[4]))
	{
		char *p = cptr + 4;
		while (*p == ' ' || *p == '\t') p++;
		if (*p == '(' || *p == '-' ||
		    (tolower((unsigned char)p[0]) == 's' &&
		     tolower((unsigned char)p[1]) == 't' &&
		     tolower((unsigned char)p[2]) == 'e' &&
		     tolower((unsigned char)p[3]) == 'p' &&
		     !is_ident_tail((unsigned char)p[4])))
		{
			cptr = p;
			skip_to_stmt_end();
			return ILLEGAL;
		}
	}
	/* GW-BASIC graphics GET (x1,y1)-(x2,y2), arr / PUT (x,y), arr */
	if ((strncmp(cptr, "get", 3) == 0 || strncmp(cptr, "put", 3) == 0) &&
	    !is_ident_tail((unsigned char)cptr[3]))
	{
		char *p = cptr + 3;
		while (*p == ' ' || *p == '\t') p++;
		if (*p == '(')
		{
			cptr = p;
			skip_to_stmt_end();
			return ILLEGAL;
		}
	}
	/* GW-BASIC TIME$ = expr / DATE$ = expr clock-set statements */
	if ((strncmp(cptr, "time$", 5) == 0 || strncmp(cptr, "date$", 5) == 0))
	{
		char *p = cptr + 5;
		while (*p == ' ' || *p == '\t') p++;
		if (*p == '=')
		{
			cptr = p;
			skip_to_stmt_end();
			return ILLEGAL;
		}
	}
	/* RANDOM as alias for RANDOMIZE (classic DEC/MBASIC) */
	if (strncmp(cptr, "random", 6) == 0 && !is_ident_tail((unsigned char)cptr[6]))
	{
		char *p = cptr + 6;
		while (*p == ' ' || *p == '\t') p++;
		if (*p != '=')
		{
			cptr += 6;
			return RANDOMIZESYM;
		}
	}
	for (k = 0; gw[k]; k++)
	{
		size_t n = strlen(gw[k]);
		if (strncmp(cptr, gw[k], n) == 0 && !is_ident_tail((unsigned char)cptr[n]))
		{
			char *p = cptr + n;
			while (*p == ' ' || *p == '\t') p++;
			if (*p != '=')
			{
				cptr += n;
				skip_to_stmt_end();
				return ILLEGAL;
			}
		}
	}
	return 0;
}


int lookup(void)
{
	Key *k;
	Symbol *Sym;
	char *c;
	int i, typech;

	sval= name;
	for(c=cptr; *c && (isalnum(*c) || *c == '_');c++) 
	if ( isupper(*c) )
		*c= tolower(*c);
	if (at_stmt_start && *cptr >= 'a' && *cptr <= 'z')
	{
		int gw_tok = match_gwbasic_stmt();
		if (gw_tok)
			return gw_tok;
	}
	/* DEC BASIC-PLUS OPEN fname$ AS FILE [#]ch: skip optional FILE keyword */
	if (prev_tok == ASSYM && strncmp(cptr, "file", 4) == 0 &&
	    !is_ident_tail((unsigned char)cptr[4]))
	{
		cptr += 4;
		return yylex_raw();
	}
	/* Context-sensitive keywords after DO/LOOP/EXIT */
	if ((prev_tok == DOSYM || prev_tok == LOOPSYM) &&
	    strncmp(cptr, "until", 5) == 0 && !is_ident_tail((unsigned char)cptr[5]))
	{
		cptr += 5;
		return UNTILSYM;
	}
	if (prev_tok == EXITSYM)
	{
		if (strncmp(cptr, "do", 2) == 0 && !is_ident_tail((unsigned char)cptr[2]))
		{
			cptr += 2;
			return DOSYM;
		}
		if (strncmp(cptr, "for", 3) == 0 && !is_ident_tail((unsigned char)cptr[3]))
		{
			cptr += 3;
			return FORSYM;
		}
		if (strncmp(cptr, "function", 8) == 0 && !is_ident_tail((unsigned char)cptr[8]))
		{
			cptr += 8;
			return FUNCDEFSYM;
		}
		if (strncmp(cptr, "sub", 3) == 0 && !is_ident_tail((unsigned char)cptr[3]))
		{
			cptr += 3;
			return SUBDEFSYM;
		}
	}
	/* ANSI Full BASIC INPUT PROMPT "str": varlist */
	if (prev_tok == INPUTSYM && strncmp(cptr, "prompt", 6) == 0 &&
	    !is_ident_tail((unsigned char)cptr[6]))
	{
		cptr += 6;
		return yylex_raw();
	}
	/* SELECT CASE: CASE IS <op> expr */
	if (in_case && (prev_tok == CASESYM || prev_tok == ',') &&
	    strncmp(cptr, "is", 2) == 0 && !is_ident_tail((unsigned char)cptr[2]))
	{
		char *p = cptr + 2;
		while (*p == ' ' || *p == '\t') p++;
		if (*p == '<' || *p == '>' || *p == '=')
		{
			cptr += 2;
			return ISSYM;
		}
	}
	/* After SUB / FUNCTION / CALL, the next word is always a user identifier */
	if (prev_tok == FUNCDEFSYM || prev_tok == SUBDEFSYM || prev_tok == CALLSYM)
		goto scan_ident;
	if (*cptr >= 'a' && *cptr <= 'z')
	for (k= keywords+kex[*cptr-'a']; k->name != 0 && *(k->name)== *cptr;k++)
		if ( strncmp(cptr,k->name,k->length)==0)
		{
			unsigned char after = (unsigned char)*(cptr + k->length);
			/* Statement-only keywords must not hijack identifiers like GetDiff/PrintRow */
			if (!at_stmt_start && isalpha(after) &&
			    (k->token == GETSYM || k->token == PUTSYM || k->token == PRINTSYM ||
			     k->token == OPENSYM || k->token == CLOSESYM || k->token == READSYM ||
			     k->token == WRITESYM || k->token == LETSYM || k->token == DIMSYM ||
			     k->token == CALLSYM || k->token == FORSYM || k->token == NEXTSYM ||
			     k->token == STOPSYM || k->token == ENDSYM || k->token == RETURNSYM ||
			     k->token == SWAPSYM || k->token == POKESYM || k->token == RESTORESYM ||
			     k->token == WHILESYM || k->token == WENDSYM || k->token == CLEARSYM ||
			     k->token == FIELDSYM || k->token == LSETSYM ||
			     k->token == DEFSYM || k->token == ERRORSYM || k->token == RANDOMIZESYM ||
			     k->token == OPTIONSYM || k->token == CHANGESYM || k->token == ONSYM))
				continue;
			/* if ( isalnum( *(cptr+k->length) )) *//* EHB */
			if ( isalnum( after ) &&	/* EHB */
				k->token == FUNCTION &&	/* EHB */
				!(in_if_cond && k->classvalue == RNDSYM &&
				  strncmp(cptr + k->length, "then", 4) == 0))
				continue; 
			/* OPEN ... AS keyword must be a standalone word (do not hijack ASMSUB/ASK) */
			if (k->token == ASSYM && is_ident_tail(after))
				continue;
			/* Non-statement / binary-clause keywords cannot start a statement or
			 * appear where a value/variable is expected (e.g. TOTAL=0, X=TOTAL+1,
			 * TODAY$=DATE$, ORDER=1, MODE=2), while preserving spaceless classic
			 * BASIC like fori=1tolen(pn$) and ifa$>"z"ora$<"A" where prev_tok is a
			 * value/literal/identifier.
			 */
			if (k->token == TOSYM || k->token == ASSYM || k->token == ANDSYM ||
			    k->token == ORSYM || k->token == XORSYM || k->token == MODSYM ||
			    k->token == EQVSYM || k->token == IMPSYM || k->token == STEPSYM ||
			    k->token == THENSYM || k->token == USINGSYM ||
			    k->token == BASESYM)
			{
				int value_pos = at_stmt_start ||
					prev_tok == '=' || prev_tok == '+' || prev_tok == '-' ||
					prev_tok == '*' || prev_tok == '/' || prev_tok == '^' ||
					prev_tok == '(' || prev_tok == ',' || prev_tok == ';' ||
					prev_tok == RELOP || prev_tok == PRINTSYM || prev_tok == IFSYM ||
					prev_tok == ELSEIFSYM || prev_tok == DOSYM || prev_tok == UNTILSYM ||
					prev_tok == CALLSYM ||
					prev_tok == ANDSYM || prev_tok == ORSYM || prev_tok == XORSYM ||
					prev_tok == NOTSYM || prev_tok == MODSYM || prev_tok == EQVSYM ||
					prev_tok == IMPSYM || prev_tok == LETSYM || prev_tok == FORSYM ||
					prev_tok == NEXTSYM || prev_tok == DIMSYM || prev_tok == READSYM ||
					prev_tok == INPUTSYM || prev_tok == TOSYM || prev_tok == STEPSYM ||
					prev_tok == SWAPSYM || prev_tok == WHILESYM || prev_tok == ONSYM ||
					prev_tok == OPENSYM || prev_tok == SELECTSYM ||
					prev_tok == CASESYM || prev_tok == ISSYM;
				if (k->token == MODSYM && value_pos && !at_stmt_start)
				{
					char *p = cptr + k->length;
					while (*p == ' ' || *p == '\t') p++;
					if (*p == '(')
					{
						cptr += k->length;
						yylval.integer = MODFCNSYM;
						return FUNCTION;
					}
				}
				if (at_stmt_start ||
				    (value_pos && (isalpha(after) || after == '_' || after == '.' ||
				                   after == '$' || after == '%' || after == '!' || after == '#')))
					continue;
			}
			/* TI-99 SEG$ alias for MID$ requires trailing '$' */
			if (k->token == MIDSYM && strcmp(k->name, "seg") == 0 && after != '$')
				continue;
			/* Variable names starting with NOT/ERR/ERL/LINE/OPEN/... when
			 * followed by '$', '%', '!', '_', '.' (preserving MID$, INKEY$,
			 * INPUT$, REM., DATA.05, ILLEGAL, and I/O PRINT#1/INPUT#1/...).
			 */
			if (k->token != FUNCTION && k->token != ILLEGAL &&
			    ((after == '$' && k->token != MIDSYM && k->token != INKEYSYM &&
			      k->token != INPUTSYM) ||
			     after == '%' || after == '!' || after == '_' ||
			     (after == '.' && k->token != REMSYM && k->token != DATASYM) ||
			     (after == '#' && k->token != PRINTSYM && k->token != INPUTSYM &&
			      k->token != WRITESYM && k->token != CLOSESYM &&
			      k->token != GETSYM && k->token != PUTSYM && k->token != FIELDSYM)))
				continue;
			/* Avoid hijacking REMAINDER = ... or REM$ = ... as a REM comment */
			if (k->token == REMSYM && (isalpha(after) || after == '$' || after == '%' || after == '(' || after == '='))
			{
				char *p = cptr + k->length;
				while (isalnum((unsigned char)*p) || *p == '_' || *p == '.') p++;
				if (*p == '$' || *p == '%' || *p == '!' || *p == '#') p++;
				while (*p == ' ' || *p == '\t') p++;
				if (*p == '=' || *p == '(' || after == '$' || after == '%')
					continue;
			}
			/* ILLEGAL statement keywords (NAME, RUN, WAIT, WIDTH, LIST, ...)
			 * only match at statement start and not as variable/array names
			 * (e.g. INPUT NAME$, NAME$ = "X", RUN = 1, LIST(I) = 2).
			 */
			if (k->token == ILLEGAL)
			{
				char *p = cptr + k->length;
				if (!at_stmt_start)
					continue;
				if (*p == '$' || *p == '%' || *p == '!' || *p == '#')
					p++;
				while (*p == ' ' || *p == '\t')
					p++;
				if (*p == '=' || *p == '(')
					continue;
			}
			/* 1-arg FUNCTION keywords require '(' so scalar variables like
			 * LOC, POS, VAL, LEN, INT, EXP, SIN, LOG are not hijacked.
			 */
			if (k->token == FUNCTION &&
			    k->classvalue != RNDSYM && k->classvalue != EOFSYM &&
			    k->classvalue != TIMERSYM && k->classvalue != TIMESYM &&
			    k->classvalue != DATESYM && k->classvalue != CSRLINSYM)
			{
				char *p = cptr + k->length;
				if (*p == '$' || *p == '%' || *p == '!' || *p == '#')
					p++;
				while (*p == ' ' || *p == '\t')
					p++;
				if (*p != '(')
					continue;
			}
			/* New $-suffixed functions only match with trailing '$' */
			if (k->token == FUNCTION &&
			    (k->classvalue == TIMESYM || k->classvalue == DATESYM ||
			     k->classvalue == UCASESYM || k->classvalue == LCASESYM ||
			     k->classvalue == LTRIMSYM || k->classvalue == RTRIMSYM))
			{
				if (after != '$')
					continue;
			}
			/* 0-arg GW-BASIC builtins must not hijack variables/arrays */
			if (k->token == FUNCTION &&
			    (k->classvalue == TIMERSYM || k->classvalue == CSRLINSYM ||
			     k->classvalue == TIMESYM || k->classvalue == DATESYM))
			{
				char *p = cptr + k->length;
				if (*p == '$' && (k->classvalue == TIMESYM || k->classvalue == DATESYM))
					p++;
				else if (*p == '$' || *p == '%' || *p == '!' || *p == '#')
					continue;
				while (*p == ' ' || *p == '\t')
					p++;
				if (*p == '=' || *p == '(')
					continue;
			}
                                /* keywords door delimiters gescheiden */
			cptr += k->length;
			yylval.integer= k->classvalue;
			if (debug) printf("lookup:%d %d\n",
					 k->classvalue,k->token);
			if ( k->token == FUNCTION)
			{
				/* stripp type character */
				typech=typechar();
			}
				/* REM runs to end of line; ILLEGAL skips to ':' or '\n';
				 * DATA scans its raw comma-separated items into data_line_buf.
				 */
				if ( k->token == REMSYM ) {
					while ( *cptr && *cptr!='\n')
						cptr++;
					if (!at_stmt_start && !expect_lineno) {
						if (*cptr == '\n') cptr++;
						return EOLN;
					}
				}
				else if ( k->token == THENSYM ) {
					/* Block IF ... THEN followed only by whitespace/comment/EOLN */
					char *p = cptr;
					while (*p == ' ' || *p == '\t' || *p == '\r') p++;
					if (*p == '\n' || *p == '\0' || *p == '\'' || *p == '!' || *p == 0x1a ||
					    (tolower((unsigned char)p[0]) == 'r' &&
					     tolower((unsigned char)p[1]) == 'e' &&
					     tolower((unsigned char)p[2]) == 'm' &&
					     !is_ident_tail((unsigned char)p[3])))
						return BLOCKTHEN;
				}
				else if ( k->token==ILLEGAL)
					skip_to_stmt_end();
				else if ( k->token == DATASYM )
					scan_data_stmt();
				return( k->token);
		}
	/* ANSI Minimal BASIC / Microsoft BASIC-80 two-word GO TO and GO SUB */
	if (cptr[0] == 'g' && cptr[1] == 'o' && (cptr[2] == ' ' || cptr[2] == '\t'))
	{
		char *p = cptr + 2;
		while (*p == ' ' || *p == '\t') p++;
		if ((p[0] == 't' || p[0] == 'T') && (p[1] == 'o' || p[1] == 'O') &&
		    !isalpha((unsigned char)p[2]) && p[2] != '_')
		{
			cptr = p + 2;
			return(GOTOSYM);
		}
		if ((p[0] == 's' || p[0] == 'S') && (p[1] == 'u' || p[1] == 'U') &&
		    (p[2] == 'b' || p[2] == 'B') &&
		    !isalpha((unsigned char)p[3]) && p[3] != '_')
		{
			cptr = p + 3;
			return(GOSUBSYM);
		}
	}
	/* GW-BASIC / DEC / ANSI allows whitespace between FN and the function name:
	 * e.g. DEF FN R(Q) = ... or X = FN R(Q).
	 */
	if (cptr[0] == 'f' && cptr[1] == 'n' && (cptr[2] == ' ' || cptr[2] == '\t'))
	{
		char *p = cptr + 2;
		while (*p == ' ' || *p == '\t') p++;
		if (isalpha((unsigned char)*p))
		{
			name[0] = 'f';
			name[1] = 'n';
			i = 2;
			while ((isalnum((unsigned char)*p) || *p == '.' || *p == '_') && i < SIGNIFICANT)
				name[i++] = tolower((unsigned char)*p++);
			while (isalnum((unsigned char)*p) || *p == '.' || *p == '_') p++;
			name[i] = 0;
			cptr = p;
			typech = typechar();
			if (typech == STRINGTYPE && i < SIGNIFICANT + 1)
			{
				name[i++] = '$';
				name[i] = 0;
			}
			Sym = srchsymbol(name);
			yylval.Sptr = Sym;
			if (typech)
				Sym->symtype = typech;
			return(FUNCTID);
		}
	}
scan_ident:
	/* Is it  a function  name ? */
	c=cptr;
	/* Identifier found, update the symbol table */
	i=0;
	while (( isalnum(*c) || *c == '.' || *c == '_') && i < SIGNIFICANT)
		name[i++]= *c++;
	while (isalnum(*c) || *c == '.' || *c == '_') c++; /* skip rest */
	name[i]=0;
	/* Spaceless classic BASIC IF conditions like IF R=ITHEN 1400 or IFM=HTHENGOSUB100 */
	if (in_if_cond && i >= 5 && i <= 6 && strcmp(name + i - 4, "then") == 0 &&
	    *c != '$' && *c != '%' && *c != '!' && *c != '#' && *c != '(' && *c != '=')
	{
		c -= 4;
		i -= 4;
		name[i] = 0;
	}
	else if (in_if_cond && i >= 6)
	{
		/* Handle e.g. HTHENGOSUB100 / HTHENGOTO100 / HTHENPRINT */
		char *tp = strstr(name + 1, "then");
		if (tp && (tp - name) <= 2 &&
		    (strncmp(tp + 4, "goto", 4) == 0 || strncmp(tp + 4, "gosub", 5) == 0 ||
		     strncmp(tp + 4, "print", 5) == 0 || strncmp(tp + 4, "let", 3) == 0 ||
		     strncmp(tp + 4, "if", 2) == 0 || isdigit((unsigned char)tp[4])))
		{
			int prefix_len = (int)(tp - name);
			c = cptr + prefix_len;
			i = prefix_len;
			name[i] = 0;
		}
	}
	else if (in_for && i >= 3)
	{
		/* Spaceless classic BASIC FORP=PTO1STEP-1 -> split P + TO */
		char *tp = strstr(name + 1, "to");
		if (tp && (tp - name) <= 2 &&
		    (tp[2] == '\0' || isdigit((unsigned char)tp[2])))
		{
			int prefix_len = (int)(tp - name);
			c = cptr + prefix_len;
			i = prefix_len;
			name[i] = 0;
		}
	}
	cptr=c;
	typech= typechar();
	/* Keep string ($) and explicit integer (%) variables distinct from
	 * default numeric variables of the same base name (standard BASIC).
	 */
	if (typech == STRINGTYPE && i < SIGNIFICANT + 1)
	{
		name[i++] = '$';
		name[i] = 0;
	}
	else if (typech == INTTYPE && i < SIGNIFICANT + 1 &&
		 deftype[((unsigned char)name[0]) & 0x7f] != INTTYPE)
	{
		name[i++] = '%';
		name[i] = 0;
	}
	/* Declared user FUNCTION / SUB names take precedence over array '[' namespace */
	if (prev_tok == FUNCDEFSYM || prev_tok == SUBDEFSYM)
	{
		Sym = srchsymbol(name);
		yylval.Sptr = Sym;
		if (typech)
			Sym->symtype = typech;
		return(IDENTIFIER);
	}
	{
		Symbol *gf = findglobal(name);
		if (gf && (gf->isfunction == 3 || gf->isfunction == 4))
		{
			if (prev_tok == CALLSYM || at_stmt_start)
			{
				yylval.Sptr = gf;
				return(SUBID);
			}
		}
		if (gf && (gf->isfunction == 1 || gf->isfunction == 2))
		{
			char *p = cptr;
			while (*p == ' ' || *p == '\t') p++;
			if (*p == '(')
			{
				yylval.Sptr = gf;
				return(FUNCTID);
			}
		}
	}
	/* DEC CHANGE A$ TO A1: non-string operand is an array name without '(' */
	if ((prev_tok == CHANGESYM || (in_change && prev_tok == TOSYM)) &&
	    typech != STRINGTYPE && i < SIGNIFICANT + 2)
	{
		name[i++] = '[';
		name[i] = 0;
		Sym = srchsymbol(name);
		yylval.Sptr = Sym;
		if (typech)
			Sym->symtype = typech;
		return(IDENTIFIER);
	}
	/* Standard BASIC keeps array variables A(...) in a separate namespace
	 * from scalar variables A of the same name (e.g. DIM T(20) + FOR T=1 TO 10).
	 */
	{
		int is_dyn_dim = 0;
		if (!in_data && prev_tok != CALLSYM &&
		    !((name[0] == 'f' || name[0] == 'F') && (name[1] == 'n' || name[1] == 'N')))
		{
			char *p = cptr;
			while (*p == ' ' || *p == '\t')
				p++;
			if (*p == '(' && i < SIGNIFICANT + 2)
			{
				/* Count top-level commas and check if DIM bounds are dynamic */
				const char *q = p + 1;
				int d = 1, commas = 0, in_str = 0;
				while (*q && *q != '\n' && d > 0)
				{
					if (*q == '"') in_str = !in_str;
					else if (!in_str)
					{
						if (*q == '(') { d++; is_dyn_dim = 1; }
						else if (*q == ')') d--;
						else if (*q == ',' && d == 1) commas++;
						else if (in_dim && paren_depth == 0 && d == 1 && !is_dyn_dim)
						{
							if (isdigit((unsigned char)*q) || *q == ' ' || *q == '\t')
								;
							else if (tolower((unsigned char)q[0]) == 't' &&
							         tolower((unsigned char)q[1]) == 'o' &&
							         !isalnum((unsigned char)q[2]))
								q++;
							else
								is_dyn_dim = 1;
						}
					}
					q++;
				}
				pending_array_dims = commas + 1;
				name[i++] = '[';
				name[i] = 0;
			}
		}
		Sym= srchsymbol(name);
		yylval.Sptr = Sym;
		if (Sym->symtype!=DEFAULTTYPE)
		{
			if (typech && typech!=Sym->symtype && wflag)
				warning("type re-declared,ignored");
		}
		if ( typech)
			Sym->symtype=typech;
		if (debug) printf("lookup:%p Identifier\n",(void*)Sym);
		if ( (name[0]=='f' || name[0]=='F') &&
		     (name[1]=='n' || name[1]=='N') )
			return(FUNCTID);
		if (in_dim && paren_depth == 0 && is_dyn_dim)
			return(DYNARRAYID);
		return(IDENTIFIER);
	}
}



/* Parsing unsigned numbers */
int readconstant(void)
{
	/* yylex_raw has checked the prefix and first digit. */
	int shift = (cptr[1] == 'H' || cptr[1] == 'h') ? 4 : 3;
	uint32_t bits = 0;
	int overflow = 0;
	cptr += 2;
	while (shift == 4 ? isxdigit((unsigned char)*cptr) : (*cptr >= '0' && *cptr <= '7')) {
		int c = (unsigned char)*cptr++;
		unsigned digit = isdigit(c) ? c - '0' : tolower(c) - 'a' + 10;
		if (bits > (UINT32_MAX >> shift))
			overflow = 1;
		bits = (bits << shift) | digit;
	}
	if (overflow)
		error("integer constant exceeds 32 bits");
	ival = bits <= INT32_MAX ? (int)bits : -1 - (int)(UINT32_MAX - bits);
	return(INTVALUE);
}



#ifdef ____
/* Computes base to the power exponent. This was not done in the old
   compiler                                                          */
double powr(double base,int exp)
{
	int i;
	double result;
	int abs_exp;

	if ( exp < 0 )
		abs_exp = -exp;
	else
		abs_exp = exp;
		
	result = 1.0;
	for ( i = 1; i <= abs_exp; i++ ) {
		result = result * base;
	}

	if ( exp < 0 )
		return ( 1.0 / result );
	else
		return ( result );
}
#endif


int number(void)
{
	long	i1;
	unsigned long u1 = 0;
	int overflow = 0;
	register char *c;
	static char	numbuf[256];
	register char *d = numbuf;

	dval = numbuf;
	c=cptr;
	while (*c == '0') c++;
	while (isdigit((unsigned char)*c)){
		unsigned long dig = (unsigned long)(*c - '0');
		if (!overflow) {
			if (u1 > ((unsigned long)LONG_MAX - dig) / 10UL)
				overflow = 1;
			else
				u1 = u1 * 10UL + dig;
		}
		if (d < &numbuf[255]) *d++ = *c;
		c++;
	}
	i1 = (long)u1;
	if (d == numbuf) *d++ = '0';
	cptr=c;
	{
		int has_exp = ((*c == 'e' || *c == 'E' || *c == 'd' || *c == 'D') &&
			(isdigit((unsigned char)c[1]) ||
			 ((c[1] == '+' || c[1] == '-') && isdigit((unsigned char)c[2]))));
		if ( *c != '.' && !has_exp ) {
			int suf = 0;
			if (*c == '%' || *c == '!' || *c == '#') {
				suf = *c;
				cptr = ++c;
			}
			if ( suf == '!' || suf == '#' || i1> MAXINT || i1<MININT || overflow) {
				int lineno_pos = expect_lineno ||
					prev_tok == GOTOSYM || prev_tok == GOSUBSYM ||
					prev_tok == THENSYM || prev_tok == ELSESYM ||
					prev_tok == RESTORESYM || (in_ongoto && prev_tok == ',');
				if (lineno_pos && suf == 0 && !overflow && i1 >= 0 && i1 <= 999999L) {
					ival = (int)i1;
					return(INTVALUE);
				}
				*d = 0;
				return(FLTVALUE);
			}
			/*NOSTRICT*/ ival= i1;
#ifdef YYDEBUG
			if (yydebug) printf("number:INTVALUE %ld",(long)i1);
#endif
			return(INTVALUE);
		}
	}
	/* handle floats */
	if (*c == '.') {
		if (d < &numbuf[255]) *d++ = *c;
		c++;
		while ( isdigit(*c)){
			if (d < &numbuf[255]) *d++ = *c;
			c++;
		}
	}
	/* handle exponential part */
	if ( (*c == 'e' || *c == 'E' || *c == 'd' || *c == 'D') &&
	     (isdigit((unsigned char)c[1]) ||
	      ((c[1] == '+' || c[1] == '-') && isdigit((unsigned char)c[2]))) ){
		if (d < &numbuf[254]) *d++ = 'e';
		c++;
		if ( *c=='-' || *c=='+') {
			if (d < &numbuf[255]) *d++ = *c;
			c++;
		}
		while (isdigit(*c)){
			if (d < &numbuf[255]) *d++ = *c;
			c++;
		}
		if (*(d-1) == 'e') *d++ = '0';
	}
	if (*c == '!' || *c == '#')
		c++;
	*d = 0;
	cptr=c;
#ifdef YYDEBUG
	if (yydebug) printf("number:FLTVALUE %s",dval);
#endif
	return(FLTVALUE);
}



/* Maximale grootte van een chunk; >= 4 */
#define CHUNKSIZE 123



int scanstring(void)
{
	int i,length=0;
	char buffer[CHUNKSIZE],*bufp = buffer;

	/* generate label here */
	if (! in_data) yylval.integer= genemlabel();
	if ( *cptr== '"') cptr++;
	sval= cptr;
	while ( *cptr )
	{
		if (*cptr == '"') {
			/* TI-99 / BASIC doubled-quote escape inside string literals */
			if (*(cptr + 1) == '"') {
				*bufp++ = '"';
				if ( bufp >= buffer + CHUNKSIZE - 4 ) {
					if (! in_data)
						C_con_scon(buffer,(arith)(bufp-buffer));
					bufp = buffer;
				}
				cptr += 2;
				length++;
				continue;
			}
			break;
		}
		if (*cptr == '\n' || *cptr == '\r' || *cptr == 0x1a)
			break;
		*bufp++ = *cptr;
		if ( bufp >= buffer + CHUNKSIZE - 4 ) {
			if (! in_data)
				C_con_scon(buffer,(arith)(bufp-buffer));
			bufp = buffer;
		}
		cptr++;
		length++;
	}
	*bufp++ = 0;
	if (*cptr == '"') {
		*cptr = 0;
		cptr++;
	}
	if (! in_data) {
		C_con_scon(buffer,(arith)(bufp-buffer));
		i=yylval.integer;
		yylval.integer= genemlabel();
		C_rom_dlb((label)i,(arith)0);
		C_rom_icon("9999",(arith)BEMINTSIZE);
		C_rom_icon(myitoa(length),(arith)BEMINTSIZE);
	}
#ifdef YYDEBUG
	if (yydebug) printf("STRVALUE found\n");
#endif
	return(STRVALUE);
}



static int yylex_raw(void)
{
	char *c;

	/* Here is the big switch */
	c= cptr;
	/* Tolerate unnumbered REM comment lines after at least one numbered line */
	if (expect_lineno && seen_numbered_line &&
	    (c[0] == 'r' || c[0] == 'R') &&
	    (c[1] == 'e' || c[1] == 'E') &&
	    (c[2] == 'm' || c[2] == 'M') &&
	    !is_ident_tail((unsigned char)c[3]))
	{
		while (*cptr && *cptr != '\n')
			cptr++;
		if (*cptr == '\n')
			cptr++;
		return(EOLN);
	}
	switch(*c){
		case 'a': case 'b': case 'c': case 'd': case 'e':
		case 'f': case 'g': case 'h': case 'i': case 'j':
		case 'k': case 'l': case 'm': case 'n': case 'o':
		case 'p': case 'q': case 'r': case 's': case 't':
		case 'u': case 'v': case 'w': case 'x': case 'y':
		case 'z': case 'A': case 'B': case 'C': case 'D':
		case 'E': case 'F': case 'G': case 'H': case 'I':
		case 'J': case 'K': case 'L': case 'M': case 'N':
		case 'O': case 'P': case 'Q': case 'R': case 'S':
		case 'T': case 'U': case 'V': case 'W': case 'X':
		case 'Y': case 'Z': case '_': 
			return(lookup());
	
		case '0': case '1': case '2': case '3': case '4':
		case '5': case '6': case '7': case '8': case '9':
		case '.':
			return(number());

		case '\'':
		case '!':
			/* comment at end of line (GW-BASIC ' and ANSI Full BASIC / DEC !) */
			while ( *cptr != '\n' && *cptr) cptr++;
			/* FALLTHROUGH */
		case '\n':
			if (*cptr) cptr++;
			return(EOLN);
		case 0:
		case 0x1a:
#ifdef YYDEBUG
			if ( yydebug) printf("end of buffer");
#endif
			*cptr = 0;
			return(0);
		case '"':
			return(scanstring());
		/* handle double operators */
		case ' ':
		case '\t':
		case '\r':
			cptr++;
			return(yylex_raw());
		case '&':
			if (((*(c+1) == 'H' || *(c+1) == 'h') && isxdigit((unsigned char)*(c+2))) ||
			    ((*(c+1) == 'O' || *(c+1) == 'o') && *(c+2) >= '0' && *(c+2) <= '7'))
				return(readconstant());
			if (at_stmt_start)
			{
				cptr++;
				return(PRINTSYM);
			}
			/* TI-99/4A BASIC string concatenation operator '&' */
			cptr++;
			return('+');
		case ':':
			cptr++;
			if (in_using && paren_depth == 0)
			{
				/* TI-99 / DEC PRINT USING fmt: exprs separator */
				in_using = 0;
				return(';');
			}
			if (in_print)
			{
				/* TI-99/4A BASIC uses ':' inside PRINT as a newline
				 * separator (e.g. PRINT TAB(8):"*": :TAB(12);"X").
				 */
				char *p = cptr;
				while (*p == ' ' || *p == '\t' || *p == ':')
					p++;
				if (*p == '"' ||
				    (((tolower((unsigned char)p[0]) == 't' &&
				       tolower((unsigned char)p[1]) == 'a' &&
				       tolower((unsigned char)p[2]) == 'b') ||
				      (tolower((unsigned char)p[0]) == 's' &&
				       tolower((unsigned char)p[1]) == 'p' &&
				       tolower((unsigned char)p[2]) == 'c')) &&
				     (p[3] == '(' || p[3] == ' ' || p[3] == '\t')))
					return(NLSEP);
			}
			return(':');
		case '[':
			/* GW-BASIC / MBASIC allows [expr] as synonym for (expr) on arrays */
			cptr++;
			return('(');
		case ']':
			cptr++;
			return(')');
		case '?':
			cptr++;
			return(PRINTSYM);
		case '\\':
			cptr++;
			if (starts_stmt_keyword(cptr))
				return(':');
			return('\\');
		case '=':
			if ( *(c+1)=='>'){
				cptr = c + 2;
				yylval.integer = GESYM;
				return(RELOP);
			}
			if ( *(c+1)=='<'){
				cptr = c + 2;
				yylval.integer = LESYM;
				return(RELOP);
			}
			cptr++;
			return('=');
		case '>':
			if ( *(c+1)=='='){
				c++; c++;
				cptr=c;
				yylval.integer= GESYM;
				return(RELOP);
			}
			yylval.integer= '>';
			cptr++;
			return(RELOP);
		case '<':
			if ( *(c+1)=='='){
				c++; c++; 
				cptr=c; 
				yylval.integer=LESYM; 
				return(RELOP);
			} else
				if ( *(c+1)=='>'){
					c++; c++; 
					cptr=c; 
					yylval.integer=NESYM; 
					return(RELOP);
				} 
			yylval.integer= '<';
			cptr++;
			return(RELOP);
	}
	return((unsigned char)(*cptr++));
}

int yylex(void)
{
	int tok;

	if (pending_tok)
	{
		tok = pending_tok;
		pending_tok = 0;
	}
	else
		tok = yylex_raw();

	if (tok == EOLN)
	{
		expect_lineno = 1;
		at_stmt_start = 0;
		in_if_cond = 0;
		in_print = 0;
		in_using = 0;
		in_dim = 0;
		in_for = 0;
		in_change = 0;
		in_case = 0;
		in_on = 0;
		in_ongoto = 0;
		paren_depth = 0;
	}
	else if (expect_lineno && tok == INTVALUE)
	{
		expect_lineno = 0;
		seen_numbered_line = 1;
		at_stmt_start = 1;
	}
	else if (tok == ':' || tok == THENSYM || tok == ELSESYM ||
	         tok == BLOCKTHEN || tok == BLOCKELSE)
	{
		expect_lineno = 0;
		at_stmt_start = 1;
		in_if_cond = 0;
		in_print = 0;
		in_using = 0;
		in_dim = 0;
		in_for = 0;
		in_change = 0;
		in_case = 0;
		in_on = 0;
		in_ongoto = 0;
	}
	else
	{
		if (tok == IFSYM || tok == ELSEIFSYM)
			in_if_cond = 1;
		else if (tok == PRINTSYM)
			in_print = 1;
		else if (tok == CASESYM)
			in_case = 1;
		else if (tok == USINGSYM)
			in_using = 1;
		else if (tok == DIMSYM)
			in_dim = 1;
		else if (tok == FORSYM)
			in_for = 1;
		else if (tok == TOSYM)
			in_for = 0;
		else if (tok == CHANGESYM)
			in_change = 1;
		else if (tok == ONSYM)
			in_on = 1;
		else if (tok == GOTOSYM || tok == GOSUBSYM)
		{
			in_if_cond = 0;
			if (in_on)
				in_ongoto = 1;
		}
		else if (tok == '(')
			paren_depth++;
		else if (tok == ')' && paren_depth > 0)
			paren_depth--;
		else if (in_using && paren_depth == 0 && (tok == ';' || tok == ','))
			in_using = 0;
		expect_lineno = 0;
		at_stmt_start = 0;
	}
	prev_tok = tok;
	return tok;
}
