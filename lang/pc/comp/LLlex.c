/* L E X I C A L   A N A L Y S E R   F O R   I S O - P A S C A L */

#include    <stdlib.h>
#include    <stdio.h>
#include    <string.h>
#include    "parameters.h"
#include	"debug.h"

#include	<alloc.h>
#include	<em_arith.h>
#include	<em_label.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"class.h"
#include	"const.h"
#include	"f_info.h"
#include	"idf.h"
#include	"input.h"
#include	"main.h"
#include	"type.h"
#include	"error.h"
#include	"ack_string.h"



#define	TO_LOWER(ch)	(ch |= ( ch>='A' && ch<='Z' ) ? 0x0020 : 0)

#ifdef DEBUG
extern int cntlines;
#endif

int idfsize = IDFSIZE;
struct token	dot,
		aside;

struct type	*toktype,
		*asidetype;

static int	eofseen;

int tokenseen = 0;	/* Some comment-options must precede any program text */

static void CommentOptionOne(int ci, int next_ch)
{
	int ch = next_ch;
	int on_on_minus = 0;

	switch ( ci ) {
	case 'c':		/* for strings */
	case 'd':		/* for longs */
	case 's':		/* check for standard */
	case 'u':		/* for underscores */
	case 'C':		/* for different cases */
	case 'U':		/* for underscores */
		if( tokenseen ) {
			lexwarning("the '%c' option must precede any program text", ci);
			PushBack();
			break;
		}

		if( ci == 's' && options[ci] && ch == '-' )
			lexwarning("option '%c-' overrides previous one", ci);
		if( ch == '-' ) options[ci] = 0;
		else if( ch == '+' ) options[ci] = 1;
		else PushBack();
		break;

	case 'l':	ci = 'L' ;	/* for indexing */
		/* fall through */
	case 'L':			/* FIL & LIN instructions */
	case 'R':			/* range checks */
	case 'a':			/* assertions */
		on_on_minus = 1;
		/* fall through */
	case 't':			/* tracing */
	case 'A':			/* extra array range-checks */
		if( ch == '-' ) options[ci] = on_on_minus;
		else if( ch == '+' ) options[ci] = !on_on_minus;
		else PushBack();
		break;

	case 'i':
	{
		int i = 0;

		while( ch >= '0' && ch <= '9' ) {
			i = 10 * i + (ch - '0');
			LoadChar(ch);
		}
		PushBack();
		if( tokenseen ) {
			lexwarning("the '%c' option must precede any program text", ci);
			break;
		}
		if( i <= 0 ) {
			lexwarning("bad '%c' option", ci);
			break;
		}
		max_intset = i;
		break;
	}

	default:
		PushBack();
		break;
	}
}

/* Warning: The options specified inside comments take precedence over
 * the ones on the command line.
 */
void CommentOptions(void)
{
	int ch, ci, next_ch;
	/* Parse options inside comments */

	do {
		LoadChar(ch);
		ci = ch;
		LoadChar(next_ch);
		CommentOptionOne(ci, next_ch);
		LoadChar(ch);
	} while (ch == ',' );

	PushBack();
}

#define MAX_COND_DEFS 32
static char cond_defs[MAX_COND_DEFS][32];
static int n_cond_defs = 0;
static int cond_depth = 0;

static int is_cond_defined(const char *name)
{
	int i;

	if (strcmp(name, "ack") == 0)
		return 1;
	for (i = 0; i < n_cond_defs; i++)
		if (strcmp(cond_defs[i], name) == 0)
			return 1;
	return 0;
}

static void add_cond_def(const char *name)
{
	if (!name[0] || is_cond_defined(name) || n_cond_defs >= MAX_COND_DEFS)
		return;
	strncpy(cond_defs[n_cond_defs], name, 31);
	cond_defs[n_cond_defs][31] = '\0';
	n_cond_defs++;
}

static void del_cond_def(const char *name)
{
	int i;

	for (i = 0; i < n_cond_defs; i++)
		if (strcmp(cond_defs[i], name) == 0) {
			cond_defs[i][0] = '\0';
			return;
		}
}

static int is_ascii_alpha(int ch)
{
	return (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z');
}

static int is_ascii_ident(int ch)
{
	return is_ascii_alpha(ch) || (ch >= '0' && ch <= '9') || ch == '_';
}

/* Finish skipping the remainder of an already-opened comment. */
static void FinishComment(int ch)
{
	for (;;) {
		if (class(ch) == STNL) {
			LineNumber++;
#ifdef DEBUG
			cntlines++;
#endif
		}
		else if (ch == '*') {
			LoadChar(ch);
			if (ch == ')') return;
			else continue;
		}
		else if (ch == '}') return;
		else if (ch == EOI) {
			lexerror("unterminated comment");
			return;
		}
		LoadChar(ch);
	}
}

/* Skip tokens in a false {$IFDEF}/{$IFNDEF}/{$ELSE} branch until matching
 * {$ELSE} or {$ENDIF}, keeping LineNumber accurate.
 */
static void SkipFalseCond(void)
{
	int ch;
	int nest = 0;

	for (;;) {
		LoadChar(ch);
		if (ch == EOI) {
			PushBack();
			return;
		}
		if (class(ch) == STNL) {
			LineNumber++;
#ifdef DEBUG
			cntlines++;
#endif
			continue;
		}
		if (ch == '\'') {
			for (;;) {
				LoadChar(ch);
				if (ch == '\'' || class(ch) == STNL || ch == EOI) {
					if (class(ch) == STNL) LineNumber++;
					else if (ch == EOI) PushBack();
					break;
				}
			}
			continue;
		}
		if (ch == '/') {
			LoadChar(ch);
			if (ch == '/') {
				for (;;) {
					LoadChar(ch);
					if (class(ch) == STNL) {
						LineNumber++;
						break;
					}
					if (ch == EOI) {
						PushBack();
						return;
					}
				}
			}
			else PushBack();
			continue;
		}
		if (ch == '{' || ch == '(') {
			int is_comment = (ch == '{');
			if (ch == '(') {
				LoadChar(ch);
				if (ch == '*')
					is_comment = 1;
				else
					PushBack();
			}
			if (!is_comment)
				continue;
			LoadChar(ch);
			if (ch == '$') {
				char dir[32];
				int i = 0;
				LoadChar(ch);
				while (is_ascii_ident(ch) && i < 31) {
					dir[i++] = (ch >= 'A' && ch <= 'Z') ? ch + 32 : ch;
					LoadChar(ch);
				}
				dir[i] = '\0';
				FinishComment(ch);
				if (strcmp(dir, "ifdef") == 0 || strcmp(dir, "ifndef") == 0
				    || strcmp(dir, "if") == 0 || strcmp(dir, "ifopt") == 0) {
					nest++;
				}
				else if (strcmp(dir, "endif") == 0 || strcmp(dir, "ifend") == 0) {
					if (nest == 0) {
						if (cond_depth > 0) cond_depth--;
						return;
					}
					nest--;
				}
				else if (strcmp(dir, "else") == 0) {
					if (nest == 0)
						return;
				}
			}
			else {
				FinishComment(ch);
			}
		}
	}
}

/* {$I name} / {$INCLUDE name}: the file's text is read here, as if it were
 * written in place of the directive. Looked for next to the source, then
 * in the current directory; the name's case does not matter (Turbo Pascal
 * and Turbo51 sources come from case-insensitive file systems). The file
 * name and line number are those of the included file while it is read
 * (input.c, AtEoIT, restores them). */
#include <dirent.h>
#include <strings.h>
int PushInclude(char *name);	/* input.c */
int IncludeRoom(void);

static FILE *open_nocase(const char *dir, const char *name, char *path, size_t n)
{
	FILE *fp;
	DIR *d;
	struct dirent *e;

	snprintf(path, n, "%s%s%s", dir, *dir ? "/" : "", name);
	if ((fp = fopen(path, "rb")))
		return fp;
	if (strchr(name, '/') || !(d = opendir(*dir ? dir : ".")))
		return NULL;
	while ((e = readdir(d)))
		if (!strcasecmp(e->d_name, name))	{
			snprintf(path, n, "%s%s%s", dir, *dir ? "/" : "", e->d_name);
			closedir(d);
			return fopen(path, "rb");
		}
	closedir(d);
	return NULL;
}

static void IncludeFile(const char *name)
{
	char dir[1024], path[1200];
	const char *slash = FileName ? strrchr(FileName, '/') : NULL;
	FILE *fp;
	long sz;
	char *text;

	if (slash)	{
		size_t l = (size_t)(slash - FileName);

		if (l >= sizeof dir) l = sizeof dir - 1;
		memcpy(dir, FileName, l);
		dir[l] = '\0';
	}
	else
		dir[0] = '\0';
	if (!(fp = open_nocase(dir, name, path, sizeof path))
	    && !(dir[0] && (fp = open_nocase("", name, path, sizeof path))))	{
		lexerror("include file \"%s\" not found", name);
		return;
	}
	fseek(fp, 0, SEEK_END);
	sz = ftell(fp);
	fseek(fp, 0, SEEK_SET);
	if (sz < 0 || !(text = malloc((size_t)sz + 2)))	{
		fclose(fp);
		lexerror("include file \"%s\" cannot be read", name);
		return;
	}
	sz = (long)fread(text, 1, (size_t)sz, fp);
	fclose(fp);
	/* a last line without its newline still ends here */
	text[sz++] = '\n';
	text[sz] = '\0';
	if (!IncludeRoom())	{
		lexerror("include files nested too deeply");
		free(text);
		return;
	}
	InsertText(text, (int)sz);
	PushInclude(strdup(path));
}

/* The name of {$I name}, up to the comment's end, which it consumes */
static void IncludeDirective(int ch)
{
	char name[512];
	size_t n = 0;

	while (ch == ' ' || ch == '\t')
		LoadChar(ch);
	for (;;)	{
		if (ch == '}' || ch == EOI || class(ch) == STNL)
			break;
		if (ch == '*')	{
			LoadChar(ch);
			if (ch == ')')
				break;
			if (n < sizeof name - 1) name[n++] = '*';
			continue;
		}
		if (n < sizeof name - 1) name[n++] = (char) ch;
		LoadChar(ch);
	}
	if (ch != '}' && ch != ')')
		FinishComment(ch);
	while (n && (name[n - 1] == ' ' || name[n - 1] == '\t'))
		n--;
	if (n >= 2 && name[0] == '\'' && name[n - 1] == '\'')	{
		memmove(name, name + 1, n - 2);
		n -= 2;
	}
	name[n] = '\0';
	if (!n)
		lexerror("include file name expected");
	else
		IncludeFile(name);
}

/* Handle Turbo Pascal / FPC compiler directives when not in strict -s mode.
 * Returns 1 if the comment has already been closed, 0 if SkipComment should
 * continue reading to the closing delimiter.
 */
static int HandleDirective(void)
{
	int c1, c2;

	LoadChar(c1);
	if (!is_ascii_alpha(c1)) {
		PushBack();
		return 0;
	}
	LoadChar(c2);
	if ((c1 == 'i' || c1 == 'I') && (c2 == ' ' || c2 == '\t'))	{
		/* {$I name}: an include file ({$I+}, {$I-} and {$i100}
		 * are options) */
		IncludeDirective(c2);
		return 1;
	}
	if (!is_ascii_alpha(c2)) {
		/* Single-letter ACK/Turbo option such as {$R-}, {$C+}, {$i100} */
		int ch;
		CommentOptionOne(c1, c2);
		LoadChar(ch);
		while (ch == ',') {
			int ci, next_ch;
			LoadChar(ci);
			LoadChar(next_ch);
			CommentOptionOne(ci, next_ch);
			LoadChar(ch);
		}
		PushBack();
		return 0;
	}

	/* Multi-letter directive (e.g. {$IFDEF ...}, {$MODE ...}, {$CODEALIGN ...}) */
	{
		char dir[32];
		char arg[32];
		int i = 0, j = 0, ch;

		dir[i++] = (c1 >= 'A' && c1 <= 'Z') ? c1 + 32 : c1;
		dir[i++] = (c2 >= 'A' && c2 <= 'Z') ? c2 + 32 : c2;
		LoadChar(ch);
		while (is_ascii_ident(ch) && i < 31) {
			dir[i++] = (ch >= 'A' && ch <= 'Z') ? ch + 32 : ch;
			LoadChar(ch);
		}
		dir[i] = '\0';
		if (strcmp(dir, "include") == 0) {
			IncludeDirective(ch);
			return 1;
		}
		while (ch == ' ' || ch == '\t')
			LoadChar(ch);
		while (is_ascii_ident(ch) && j < 31) {
			arg[j++] = (ch >= 'A' && ch <= 'Z') ? ch + 32 : ch;
			LoadChar(ch);
		}
		arg[j] = '\0';
		FinishComment(ch);

		if (strcmp(dir, "define") == 0) {
			add_cond_def(arg);
		}
		else if (strcmp(dir, "undef") == 0) {
			del_cond_def(arg);
		}
		else if (strcmp(dir, "ifdef") == 0) {
			cond_depth++;
			if (!is_cond_defined(arg))
				SkipFalseCond();
		}
		else if (strcmp(dir, "ifndef") == 0) {
			cond_depth++;
			if (is_cond_defined(arg))
				SkipFalseCond();
		}
		else if (strcmp(dir, "else") == 0) {
			if (cond_depth > 0)
				SkipFalseCond();
		}
		else if (strcmp(dir, "endif") == 0 || strcmp(dir, "ifend") == 0) {
			if (cond_depth > 0)
				cond_depth--;
		}
		return 1;
	}
}


static void SkipComment(void)
{
	/*	Skip ISO-Pascal comments (* ... *) or { ... }.
		Note :
			comments may not be nested (ISO 6.1.8).
			(* and { are interchangeable, so are *) and }.
	*/
	int ch;

	LoadChar(ch);
	if (ch == '$') {
		if (options['s'])
			CommentOptions();
		else if (HandleDirective())
			return;
	}
	FinishComment(ch);
}

static void SkipLineComment(void)
{
	/*	Skip Delphi / Free Pascal // line comment up to end of line.
	*/
	int ch;

	for (;;)	{
		LoadChar(ch);
		if( class(ch) == STNL )	{
			LineNumber++;
#ifdef DEBUG
			cntlines++;
#endif
			return;
		}
		if( ch == EOI )	{
			eofseen = 1;
			return;
		}
	}
}

static void AddChar(struct string *str, char **pp, int *plen, int ch)
{
	**pp = ch;
	(*pp)++;
	if( *pp - str->s_str == *plen )	{
		str->s_str = realloc(str->s_str, (unsigned int) *plen + RSTRSIZE);
		*pp = str->s_str + *plen;
		*plen += RSTRSIZE;
	}
}

static int ControlChar(void)
{
	/*	Turbo Pascal control string: the '#' has been read; read the
		character code, decimal or $hexadecimal.
	*/
	int ch, val = 0, digits = 0, hex = 0;

	LoadChar(ch);
	if( ch == '$' )	{
		hex = 1;
		LoadChar(ch);
	}
	for( ;; LoadChar(ch) )	{
		int d;

		if( ch >= '0' && ch <= '9' ) d = ch - '0';
		else if( hex && ch >= 'a' && ch <= 'f' ) d = ch - 'a' + 10;
		else if( hex && ch >= 'A' && ch <= 'F' ) d = ch - 'A' + 10;
		else break;
		if( val <= 255 ) val = val * (hex ? 16 : 10) + d;
		digits++;
	}
	PushBack();
	if( !digits )
		lexerror("character code expected after #");
	else if( val > 255 )	{
		lexerror("character code after # out of range");
		val = 0;
	}
	return val;
}

static struct string *GetString(int delim)
{
	/*	Read a Pascal string, delimited by the character ' or ".
		Unless -s is given, a string may also be a Turbo Pascal
		character string: a sequence of quoted strings and control
		characters #nn, without separating blanks, as in 'a'#13#10.
		In that case delim may be '#'.
	*/
	int ch;
	struct string *str = (struct string *)
				malloc((unsigned) sizeof(struct string));
	char *p;
	int len = ISTRSIZE;
	int empty = 0;

	str->s_str = p = malloc((unsigned int) ISTRSIZE);
	for( ; ; )	{	/* for each piece */
		char *start = p;

		if( delim == '#' )	{
			AddChar(str, &p, &len, ControlChar());
			LoadChar(ch);
		}
		else for( ; ; )	{
			LoadChar(ch);
			if( class(ch) == STNL )	{
				lexerror("newline in string");
				LineNumber++;
#ifdef DEBUG
				cntlines++;
#endif
				break;
			}
			if( ch == EOI )	{
				lexerror("end-of-file in string");
				break;
			}
			if( ch == delim )	{
				LoadChar(ch);
				if( ch != delim )
					break;
			}
			AddChar(str, &p, &len, ch);
		}
		if( p == start )
			empty = 1;
		if( delim != '"' && !options['s'] && (ch == '\'' || ch == '#') )	{
			delim = ch;
			continue;
		}
		break;
	}
	if( ch == EOI ) eofseen = 1;
	else PushBack();

	str->s_length = p - str->s_str;
	*p++ = '\0';

	/* ISO 6.1.7: string length at least 1.  Turbo Pascal also has the
	 * empty string, which is worth a zero-length character string.
	 */
	if( empty && options['s'] )	{
		lexerror("character-string: at least one character expected");
		if( str->s_length == 0 )
			str->s_length = 1;
	}

	return str;
}

static char *s_error = "illegal line directive";
static int hashseen;	/* a '#' was read by CheckForLineDirective */
int try_depth = 0;	/* active try..except/finally nesting depth */
extern int oop_types_seen;
/* An integer literal above maxint is a long constant when long is wider
 * (Turbo Pascal longint); otherwise it is clamped to maxint with a
 * warning. */
static arith int_literal(arith val, int ovfl)
{
	extern arith max_int, max_long;

	if( !ovfl && val <= max_int )	{
		toktype = int_type;
		return val;
	}
	if( !ovfl && options['d'] && long_type && val <= max_long )	{
		toktype = long_type;
		return val;
	}
	lexwarning("overflow in constant");
	toktype = int_type;
	return max_int;
}

int unit_kw_mode = 0;	/* >0 while parsing unit text: section words are tokens */
int lex_stop_at_eof = 0;	/* after the final "end.": only EOF follows */

void CheckForLineDirective(void)
{
	int	ch;
	int	i = 0;
	char		buf[IDFSIZE + 2];
	char	*c = buf;

	LoadChar(ch);

	if( ch != '#' ) {
		PushBack();
		return;
	}
	if( !options['s'] )	{
		/* Not a line directive ("# 12 \"file\"" or "#line 12"),
		 * but a Turbo Pascal control character such as #13 that
		 * happens to start a line.
		 */
		LoadChar(ch);
		PushBack();
		if( (ch >= '0' && ch <= '9') || ch == '$' )	{
			hashseen = 1;
			return;
		}
	}
	do {	/*
		 * Skip to next digit. Do not skip newlines.
		 */
		LoadChar(ch);
		if( class(ch) == STNL ) {
			LineNumber++;
			lexerror(s_error);
			return;
		}
		else if( ch == EOI ) {
			eofseen = 1;
			break;
		}
	} while( class(ch) != STNUM );
	while( class(ch) == STNUM )	{
		i = i * 10 + (ch - '0');
		LoadChar(ch);
	}
	if( ch == EOI ) {
		eofseen = 1;
	}
	while( ch != '"' && ch != EOI && class(ch) != STNL) LoadChar(ch);
	if( ch == '"' )	{
		do {
			LoadChar(ch);
			if( c < &buf[sizeof(buf) - 1] )
				*c++ = ch;	/* a longer name is cut */
			if( class(ch) == STNL ) {
				LineNumber++;
				error(s_error);
				return;
			}
		} while( ch != '"' );
		if( c > buf && c[-1] == '"' ) c--;
		*c = '\0';
		do {
			LoadChar(ch);
		} while( class(ch) != STNL );
		/*
		 * Remember the filename
		 */
		 if( !eofseen && strcmp(FileName, buf) ) {
			FileName = strdup(buf);
		}
	}
	if( eofseen ) {
		error(s_error);
		return;
	}
	LineNumber = i;
}

/* The symbol after "dot", which stays the current token: it is read and
 * put aside, so the next LLlex() returns it. */
int LLpeek(void)
{
	struct token save;
	struct type *savetype;
	int s;

	if( ASIDE )
		return ASIDE;
	save = dot;
	savetype = toktype;
	s = LLlex();
	aside = dot;
	asidetype = toktype;
	dot = save;
	toktype = savetype;
	return s;
}

/* Turbo51 (the 8051 targets, em_pc -Y): "asm" starts a block of 8051
 * assembly up to the word "end", which is kept as text (lookup.c,
 * CodeAsm); Pascal comments in it are dropped. */
static int asm_text(struct token *tk)
{
	struct string *str = (struct string *) malloc(sizeof(struct string));
	char *buf = 0;
	size_t n = 0, cap = 0;
	int ch, nch;

#define ASM_PUT(c)	do { if( n + 2 > cap ) { cap = 2 * cap + 256; \
			buf = realloc(buf, cap); if( !buf || !str ) fatal("out of memory"); } \
			buf[n++] = (char) (c); } while( 0 )
	for( ;; )	{
		LoadChar(ch);
		if( ch == EOI )	{
			lexerror("end of file inside an asm block");
			eofseen = 1;
			break;
		}
		if( ch == '\n' )	{
			LineNumber++;
			ASM_PUT(ch);
			continue;
		}
		if( ch == '{' )	{
			do	{
				LoadChar(ch);
				if( ch == '\n' ) { LineNumber++; ASM_PUT(ch); }
			} while( ch != '}' && ch != EOI );
			ASM_PUT(' ');
			continue;
		}
		if( ch == '(' )	{
			LoadChar(nch);
			if( nch == '*' )	{
				int prev = 0;

				for( ;; )	{
					LoadChar(ch);
					if( ch == EOI ) break;
					if( ch == '\n' ) { LineNumber++; ASM_PUT(ch); }
					if( prev == '*' && ch == ')' ) break;
					prev = ch;
				}
				ASM_PUT(' ');
				continue;
			}
			PushBack();
			ASM_PUT(ch);
			continue;
		}
		if( ch == '/' )	{
			LoadChar(nch);
			if( nch == '/' )	{
				do LoadChar(ch); while( ch != '\n' && ch != EOI );
				PushBack();
				continue;
			}
			PushBack();
			ASM_PUT(ch);
			continue;
		}
		if( ch == '\'' )	{
			ASM_PUT(ch);
			do	{
				LoadChar(ch);
				if( ch == EOI || ch == '\n' ) break;
				ASM_PUT(ch);
			} while( ch != '\'' );
			if( ch == '\n' ) PushBack();
			continue;
		}
		if( in_idf(ch) && !(n > 0 && (in_idf((unsigned char) buf[n - 1])
		    || buf[n - 1] == '@' || buf[n - 1] == '$')) )	{
			size_t w = n;

			do	{
				ASM_PUT(ch);
				LoadChar(ch);
			} while( in_idf(ch) );
			PushBack();
			if( n - w == 3 && (buf[w] | 0x20) == 'e' && (buf[w + 1] | 0x20) == 'n'
			    && (buf[w + 2] | 0x20) == 'd' )	{
				n = w;
				break;
			}
			continue;
		}
		ASM_PUT(ch);
	}
#undef ASM_PUT
	if( !buf ) buf = malloc(1);
	if( !buf || !str ) fatal("out of memory");
	buf[n] = 0;
	str->s_str = buf;
	str->s_length = (arith) n;
	tk->tk_data.tk_str = str;
	return tk->tk_symb = ASMTEXT;
}

int LLlex(void)
{
	/*	LLlex() is the Lexical Analyzer.
		The putting aside of tokens is taken into account.
	*/
	struct token *tk = &dot;
	int prev = tk->tk_symb;
	int ch, nch;

	toktype = error_type;

	if( ASIDE )	{	/* a token is put aside */
		*tk = aside;
		toktype = asidetype;
		ASIDE = 0;
		return tk->tk_symb;
	}

	tk->tk_lineno = LineNumber;
	tk->tk_file = FileName;

	/* the final "." of the program has been returned: stop */
	if( lex_stop_at_eof && prev == '.' )
		return tk->tk_symb = -1;

again1:
	if( eofseen )	{
		eofseen = 0;
		ch = EOI;
	}
	else if( hashseen )	{
		hashseen = 0;
		ch = '#';
	}
	else	{
again:
		LoadChar(ch);
		/* Loading the next character can also return from an include. */
		if (options['j']) {
			tk->tk_lineno = LineNumber;
			tk->tk_file = FileName;
		}
		if( !options['C'] )		/* -C : cases are different */
			TO_LOWER(ch);
	}

	switch( class(ch) )	{

	case STNL:
		LineNumber++;
		tk->tk_lineno++;
#ifdef DEBUG
		cntlines++;
#endif
		CheckForLineDirective();
		goto again1;

	case STSKIP:
		goto again;

	case STGARB:
		if( !tokenseen && (ch == '"' || ch == '_') ) {
			return tk->tk_symb = ch;
		}
		if( ch == '#' && !options['s'] )
			goto string_token;	/* Turbo Pascal #nn */
		if( ch == '"' && !options['s'] && !options['c'] )
			goto string_token;	/* Extended/HP Pascal "..." string literal */
		if( ch == '$' || (!options['s'] && (ch == '&' || ch == '%')) )	{
			/* Turbo/FPC radix integer literals: $1F (hex), &017 (octal), %1010 (binary) */
			int base = (ch == '$') ? 16 : (ch == '&' ? 8 : 2);
			int digits = 0, ovfl = 0;
			arith val = 0;

			/* Like decimal literals, a value above maxint draws an
			 * "overflow in constant" warning; it is clamped to
			 * maxint instead of wrapping.
			 */
			for( ;; )	{
				int d;

				LoadChar(ch);
				if( ch >= '0' && ch <= '9' && (ch - '0') < base ) d = ch - '0';
				else if( base == 16 && ch >= 'a' && ch <= 'f' ) d = ch - 'a' + 10;
				else if( base == 16 && ch >= 'A' && ch <= 'F' ) d = ch - 'A' + 10;
				else break;
				if( val > (max_long - d) / base ) ovfl = 1;
				else val = val * base + d;
				digits++;
			}
			if( ch == EOI ) eofseen = 1;
			else PushBack();
			if( !digits )	{
				if( base == 16 )
					lexerror("hexadecimal digit expected after $");
				else if( base == 8 )
					lexerror("octal digit expected after &");
				else
					lexerror("binary digit expected after %%");
				goto again;
			}
			if( options['s'] )
				lexerror("hexadecimal constant is not standard Pascal");
			tk->TOK_INT = int_literal(val, ovfl);
			return tk->tk_symb = INTEGER;
		}
		if( (unsigned) ch < 0177 && ch >= ' ' )
			lexerror("garbage char %c", ch);
		else
			lexerror("garbage char \\%03o", (unsigned) ch & 0377);
		goto again;

	case STSIMP:
		if( ch == '(' )	{
			LoadChar(nch);
			if( nch == '*' )	{		/* (* */
				SkipComment();
				tk->tk_lineno = LineNumber;
				goto again1;
			}
			if( nch == '.' )			/* (. is [ */
				return tk->tk_symb = '[';
			if( nch == EOI ) eofseen = 1;
			else PushBack();
		}
		else if( ch == '{' )	{
			SkipComment();
			tk->tk_lineno = LineNumber;
			goto again1;
		}
		else if( ch == '/' && !options['s'] )	{
			LoadChar(nch);
			if( nch == '/' )	{		/* // line comment */
				SkipLineComment();
				tk->tk_lineno = LineNumber;
				goto again1;
			}
			if( nch == '=' )	{		/* /= compound assignment */
				CompoundOp = '/';
				return tk->tk_symb = BECOMES;
			}
			if( nch == EOI ) eofseen = 1;
			else PushBack();
		}
		else if( ch == '@' ) ch = '^';		/* @ is ^ */
		else if( ch == '+' || ch == '-' || ch == '*' )	{
			/* Turbo Pascal compound assignment: += -= *= are an
			 * assignment whose operator is remembered here
			 */
			LoadChar(nch);
			if( nch == '=' )	{
				if( options['s'] )
					lexerror("compound assignment is not standard Pascal");
				CompoundOp = ch;
				return tk->tk_symb = BECOMES;
			}
			if( ch == '*' && nch == '*' && !options['s'] )
				return tk->tk_symb = POWOP;
			if( nch == EOI ) eofseen = 1;
			else PushBack();
		}

		return tk->tk_symb = ch;

	case STCOMP:
		LoadChar(nch);
		switch( ch )	{

		case '.':
			if( nch == '.' )			/* .. */
				return tk->tk_symb = UPTO;
			if( nch == ')' )			/* .) is ] */
				return tk->tk_symb = ']';
			break;

		case ':':
			if( nch == '=' )			/* := */
			{
				CompoundOp = 0;
				return tk->tk_symb = BECOMES;
			}
			break;

		case '<':
			if( nch == '=' )			/* <= */
				return tk->tk_symb = LESSEQUAL;
			if( nch == '>' )			/* <> */
				return tk->tk_symb = NOTEQUAL;
			break;

		case '>':
			if( nch == '=' )			/* >= */
				return tk->tk_symb = GREATEREQUAL;
			if( nch == '<' && !options['s'] )	/* >< set symmetric diff */
				return tk->tk_symb = SYMDIFF;
			break;

		default :
			crash("(LLlex, STCOMP)");
			UNREACHABLE_CODE;
		}
		if( nch == EOI ) eofseen = 1;
		else PushBack();
		return tk->tk_symb = ch;

	case STIDF:	{
		char buf[IDFSIZE + 1];
		char *tag = &buf[0];
		struct idf *id;

		do	{
			if( !options['C'] )	/* -C : cases are different */
				TO_LOWER(ch);
			if( tag - buf < idfsize )
				*tag++ = ch;
			LoadChar(ch);
		} while( in_idf(ch) );
		*tag = '\0';

		if( ch == EOI ) eofseen = 1;
		else PushBack();

		/* dtrg: removed to allow Pascal programs to access system routines
		 * (necessary to make them do anything useful). What's this for,
		 * anyway? */

#if 0
		if( buf[0] == '_' ) lexerror("underscore starts identifier");
#endif

		tk->TOK_IDF = id = str2idf(buf, 1);
		if( id->id_reserved )
			return tk->tk_symb = id->id_reserved;
		{
			extern arith sfr_base;

			if( sfr_base && !options['s'] && !strcmp(id->id_text, "asm") )
				return asm_text(tk);
		}
		/* Turbo Pascal xor/shl/shr: recognize as binary operators only
		 * immediately after a factor-ending token so ISO 7185 programs
		 * (e.g. BSI PVS CONF005) may still use them as identifiers.
		 */
		if( !options['s'] &&
		    (prev == IDENT || prev == INTEGER || prev == REAL ||
		     prev == STRING || prev == NIL ||
		     prev == ')' || prev == ']' || prev == '^') )	{
			if( !strcmp(id->id_text, "xor") )
				return tk->tk_symb = XOR;
			if( !strcmp(id->id_text, "shl") )
				return tk->tk_symb = SHL;
			if( !strcmp(id->id_text, "shr") )
				return tk->tk_symb = SHR;
			if( !strcmp(id->id_text, "and_then") )
				return tk->tk_symb = AND;
			if( !strcmp(id->id_text, "or_else") )
				return tk->tk_symb = OR;
			if( !strcmp(id->id_text, "pow") )
				return tk->tk_symb = POWOP;
		}
		if( !options['s'] )	{
			if( !strcmp(id->id_text, "__line__") )	{
				tk->TOK_INT = (arith)LineNumber;
				toktype = int_type;
				return tk->tk_symb = INTEGER;
			}
			if( !strcmp(id->id_text, "__file__") )	{
				struct string *str = (struct string *)malloc(sizeof(struct string));
				const char *fn = FileName ? FileName : "";
				str->s_length = (int)strlen(fn);
				str->s_str = strdup(fn);
				tk->tk_data.tk_str = str;
				toktype = standard_type(T_STRINGCONST, 1, str->s_length);
				return tk->tk_symb = STRING;
			}
		}
		if( !options['s'] && unit_kw_mode > 0 )	{
			if( !strcmp(id->id_text, "implementation") )
				return tk->tk_symb = IMPLEMENTATION;
			if( !strcmp(id->id_text, "initialization") )
				return tk->tk_symb = INITIALIZATION;
			if( !strcmp(id->id_text, "finalization") )
				return tk->tk_symb = FINALIZATION;
		}
		if( !options['s'] && oop_types_seen )	{
			/* Turbo Pascal / FPC reserved words (only in a program
			   with objects: ISO Pascal may use them as names) */
			if( !strcmp(id->id_text, "constructor") )
				return tk->tk_symb = CONSTRUCTOR;
			if( !strcmp(id->id_text, "destructor") )
				return tk->tk_symb = DESTRUCTOR;
		}
		if( !options['s'] && try_depth > 0 )	{
			if( !strcmp(id->id_text, "except") )
				return tk->tk_symb = EXCEPT;
			if( !strcmp(id->id_text, "finally") )
				return tk->tk_symb = FINALLY;
		}
		return tk->tk_symb = IDENT;
	}

	case STSTR:
	string_token:	{
		struct string *str = GetString(ch);

		if( ch == '#' || (ch == '"' && !options['c']) ) ch = '\'';	/* a character string */

		if( str->s_length == 1 && ch == '\'')	{
#ifdef DEBUG
			if( options['l'] )	{
				/* to prevent LexScan from crashing */
				tk->tk_data.tk_str = str;
				return tk->tk_symb = STRING;
			}
#endif
			tk->TOK_INT = *(str->s_str) & 0377;
			toktype = char_type;
			free(str->s_str);
			free((char *) str);
		}
		else	{
			if( ch == '\'' )	{
				tk->tk_data.tk_str = str;
				toktype = standard_type(T_STRINGCONST, 1, str->s_length);
			}
			else	{
				tk->tk_data.tk_str = str;
				toktype = string_type;
			}
		}
		return tk->tk_symb = STRING;
	}

	case STNUM:	{
#define INT_MODE	0
#define REAL_MODE	1

		char buf[NUMSIZE+2];
		char *np = &buf[1];
		int state = INT_MODE;

		buf[0] = '-';
		do	{
			if( np <= &buf[NUMSIZE] )
				*np++ = ch;
			LoadChar(ch);
		} while( is_dig(ch) );

		/* ISO 10206 Extended Pascal base#digits integer literal (base 2..36) */
		if( ch == '#' && !options['s'] )	{
			long base;
			arith val = 0;
			int digits = 0, ovfl = 0;
			*np = '\0';
			base = strtol(&buf[1], NULL, 10);
			if( base < 2 || base > 36 )	{
				lexerror("invalid base %ld in based integer literal", base);
				base = 10;
			}
			for( ;; )	{
				int d;
				LoadChar(ch);
				if( ch >= '0' && ch <= '9' ) d = ch - '0';
				else if( ch >= 'a' && ch <= 'z' ) d = ch - 'a' + 10;
				else if( ch >= 'A' && ch <= 'Z' ) d = ch - 'A' + 10;
				else break;
				if( d >= base ) break;
				if( val > (max_long - d) / (arith) base ) ovfl = 1;
				else val = val * (arith) base + d;
				digits++;
			}
			if( ch == EOI ) eofseen = 1;
			else PushBack();
			if( !digits )
				lexerror("digit expected after # in based integer literal");
			tk->TOK_INT = int_literal(val, ovfl);
			return tk->tk_symb = INTEGER;
		}

		if( ch == '.' )	{
			LoadChar(ch);
			if( is_dig(ch) )	{
				if( np <= &buf[NUMSIZE] )
					*np++ = '.';
				do	{
					/* fractional part */
					if( np <= &buf[NUMSIZE] )
						*np++ = ch;
					LoadChar(ch);
				} while( is_dig(ch) );
				state = REAL_MODE;
			}
			else	{
				PushBack();
				PushBack();
				goto end;
			}

		}
		if( ch == 'e' || ch == 'E' )	{
			char *tp = np;		/* save position in string */

			/* scale factor */
			if( np <= &buf[NUMSIZE] )
				*np++ = ch;
			LoadChar(ch);
			if( ch == '+' || ch == '-' )	{
				/* signed scale factor */
				if( np <= &buf[NUMSIZE] )
					*np++ = ch;
				LoadChar(ch);
			}
			if( is_dig(ch) )	{
				do	{
					if( np <= &buf[NUMSIZE] )
						*np++ = ch;
					LoadChar(ch);
				} while( is_dig(ch) );
				state = REAL_MODE;
			}
			else	{
				PushBack();
				PushBack();
				if( np - tp == 2 )	/* sign */
					PushBack();
				np = tp;		/* restore position */
				if( options['s'] )
					lexerror("separator required between number and identifier");
				goto end;
			}
		}
		/* syntax of number is correct */
		if( ch == EOI ) eofseen = 1;
		else {
			if( options['s'] && ((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z')) )
				lexerror("separator required between number and identifier");
			PushBack();
		}
	end:
		*np++ = '\0';

		if( state == INT_MODE )	{
			if( np > &buf[NUMSIZE+1] )	{
				tk->TOK_INT = 1;
				lexerror("constant too long");
			}
			else	{
				np = &buf[1];
				while (*np == '0')	/* skip leading zeros */
					np++;
				tk->TOK_INT = strtol(np, NULL, 10);
				if( (tk->TOK_INT < 0) ||
				    (strlen(np) > strlen(maxint_str)) ||
					(strlen(np) == strlen(maxint_str) &&
					strcmp(np, maxint_str) > 0) )	{
					if( options['d'] && long_type && !options['s']
					    && strlen(np) <= 18 && tk->TOK_INT >= 0
					    && tk->TOK_INT <= max_long )
						toktype = long_type;
					else	{
						lexwarning("overflow in constant");
						toktype = int_type;
					}
				}
				else
					toktype = int_type;
				return tk->tk_symb = INTEGER;
			}
			toktype = int_type;
			return tk->tk_symb = INTEGER;
		}
		/* REAL_MODE */
		tk->tk_data.tk_real = (struct real *)
						malloc(sizeof(struct real));
		/* allocate struct for inverse */
		tk->TOK_RIV = (struct real *) malloc(sizeof(struct real));
		tk->TOK_RIV->r_inverse = tk->tk_data.tk_real;
		tk->TOK_RLA = 0;
		tk->TOK_RIV->r_lab = 0;

		if( np > &buf[NUMSIZE+1] )	{
			tk->TOK_REL = strdup("0.0");
			tk->TOK_RIV->r_real = tk->TOK_REL;
			lexerror("floating constant too long");
		}
		else {
			tk->TOK_RIV->r_real = strdup(buf);
			tk->TOK_REL = tk->TOK_RIV->r_real + 1;
		}

		toktype = real_type;
		return tk->tk_symb = REAL;

		UNREACHABLE_CODE;
	}

	case STEOI:
		return tk->tk_symb = -1;

	case STCHAR:
	default:
		crash("(LLlex) Impossible character class");
		UNREACHABLE_CODE;
	}
	UNREACHABLE_CODE;
}
