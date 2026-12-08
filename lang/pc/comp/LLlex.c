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

/* Warning: The options specified inside comments take precedence over
 * the ones on the command line.
 */
void CommentOptions(void)
{
	int ch, ci;
	int	on_on_minus = 0;
	/* Parse options inside comments */

	do {
		LoadChar(ch);
		ci = ch;
		switch ( ci ) {
		case 'c':		/* for strings */
		case 'd':		/* for longs */
		case 's':		/* check for standard */
		case 'u':		/* for underscores */
		case 'C':		/* for different cases */
		case 'U':		/* for underscores */
			if( tokenseen ) {
				lexwarning("the '%c' option must precede any program text", ci);
				break;
			}

			LoadChar(ch);
			if( ci == 's' && options[ci] && ch == '-')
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
			LoadChar(ch);
			if( ch == '-' ) options[ci] = on_on_minus;
			else if( ch == '+' ) options[ci] = !on_on_minus;
			else PushBack();
			on_on_minus = 0;
			break;

		case 'i':
		{
			int i=0;

			LoadChar(ch);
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
			break;
		}
		LoadChar(ch);
	} while (ch == ',' );

	PushBack();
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
	if (ch == '$') CommentOptions();
	for (;;)	{
		if( class(ch) == STNL )	{
			LineNumber++;
#ifdef DEBUG
			cntlines++;
#endif
		}
		else if( ch == '*' )	{
			LoadChar(ch);
			if( ch == ')' ) return;		/* *) */
			else continue;
		}
		else if( ch == '}' ) return;
		else if( ch == EOI )	{
			lexerror("unterminated comment");
			break;
		}
		LoadChar(ch);
	}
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
		if( ch == '$' )	{
			/* Turbo Pascal hexadecimal integer literal: $1F */
			int digits = 0, ovfl = 0;
			arith val = 0;

			/* Like decimal literals, a value above maxint draws an
			 * "overflow in constant" warning; it is clamped to
			 * maxint instead of wrapping.
			 */
			for( ;; )	{
				int d;

				LoadChar(ch);
				if( ch >= '0' && ch <= '9' ) d = ch - '0';
				else if( ch >= 'a' && ch <= 'f' ) d = ch - 'a' + 10;
				else if( ch >= 'A' && ch <= 'F' ) d = ch - 'A' + 10;
				else break;
				if( val > (max_int - d) / 16 ) ovfl = 1;
				else val = val * 16 + d;
				digits++;
			}
			if( ch == EOI ) eofseen = 1;
			else PushBack();
			if( !digits )	{
				lexerror("hexadecimal digit expected after $");
				goto again;
			}
			if( options['s'] )
				lexerror("hexadecimal constant is not standard Pascal");
			if( ovfl )	{
				lexwarning("overflow in constant");
				val = max_int;
			}
			tk->TOK_INT = val;
			toktype = int_type;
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
			PushBack();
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
		}
		return tk->tk_symb = IDENT;
	}

	case STSTR:
	string_token:	{
		struct string *str = GetString(ch);

		if( ch == '#' ) ch = '\'';	/* a character string */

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
				goto end;
			}
		}
		/* syntax of number is correct */
		if( ch == EOI ) eofseen = 1;
		else PushBack();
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
					strcmp(np, maxint_str) > 0) )
					     lexwarning("overflow in constant");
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
