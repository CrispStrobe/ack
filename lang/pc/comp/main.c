/* M A I N   P R O G R A M */

#include    <stdlib.h>
#include    <string.h>
#include    "parameters.h"
#include	"debug.h"

#include	<em.h>
#include	<em_mes.h>
#include	<system.h>
#include	<stb.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"class.h"
#include	"const.h"
#include	"def.h"
#include	"f_info.h"
#include	"idf.h"
#include	"input.h"
#include	"main.h"
#include	"node.h"
#include	"required.h"
#include	"tokenname.h"
#include	"type.h"
#include	"scope.h"
#include	"cstoper.h"
#include	"stab.h"
#include	"options.h"
#include	"error.h"
#include	"enter.h"

char		options[128];
char		*ProgName;
char		*input = "input";
char		*output = "output";

label		data_label;
label		text_label;

struct def	*program;
extern int	fp_used;	/* set if floating point used */

extern void LLparse(void);

int Compile(char *src, char *dst);
/* The function whose body is being compiled, for Turbo Pascal's "result":
 * the name of the function result inside the function.
 */
struct def *CurrentFuncDef;
struct def *CurrentResultDef;
int CompoundOp;

void AddRequired(void);
#ifdef DEBUG
void LexScan(void);
void Info(void);
#endif

int main(int argc, char **argv)
{
	int Nargc = 1;
	char **Nargv = &argv[0];

	ProgName = *argv++;

	while( --argc > 0 )	{
		if( **argv == '-' )
			DoOption((*argv++) + 1);
		else
			Nargv[Nargc++] = *argv++;
	}
	Nargv[Nargc] = 0;	/* terminate the arg vector	*/
	if( Nargc < 2 )	{
		fprintf(stderr, "%s: Use a file argument\n", ProgName);
		return EXIT_FAILURE;
	}
	if(!Compile(Nargv[1], Nargv[2]))
		return EXIT_FAILURE;
	return EXIT_SUCCESS;
}

int Compile(char *src, char *dst)
{
	extern struct tokenname tkidf[];
	extern struct tokenname tkstandard[];
	int tk;

	if( !InsertFile(src, (char **) 0, &src) )	{
		fprintf(stderr, "%s: cannot open %s\n", ProgName, src);
		return 0;
	}
	LineNumber = 1;
	FileName = src;
	init_idf();
	InitCst();
	reserve(tkidf);
	reserve(tkstandard);

	CheckForLineDirective();
	tk = LLlex();			/* Read the first token and put */
	aside = dot;			/* it aside. In this way, options */
	asidetype = toktype;		/* inside comments will be seen */
	dot.tk_symb = tk;		/* before the program starts. */
	tokenseen = 1;

	InitScope();
	InitTypes();

	if( options['c'] ) tkclass['"'] = STSTR;
	/* Underscores in identifiers (ISO 10206, Turbo Pascal) are allowed
	 * by default; -s (standard ISO 7185 Pascal) rejects them again.
	 * -u and -U are kept for compatibility.
	 */
	if( !options['s'] ) {
		tkclass['_'] = STIDF;
		inidf['_'] = 1;
	}
	if( tk == '"' || tk == '_' ) {
		PushBack();
		ASIDE = 0;
	}

#ifdef DEBUG
	if( options['l'] )	{
		LexScan();
		return 0;	/* running the optimizer is not very useful */
	}
#endif /* DEBUG */
	C_init(word_size, pointer_size);
	if( !C_open(dst) )
		fatal("couldn't open output file");
	C_magic();
	C_ms_emx(word_size, pointer_size);
#ifdef DBSYMTAB
	if (options['g']) {
		C_ms_std(FileName, N_SO, 0);
	}
#endif /* DBSYMTAB */
	/* The program name goes into the first data block: the run-time
	 * library refers to data block 1 for the name it reports with a
	 * trap, so nothing else may claim it (see AddRequired, which
	 * allocates descriptors of its own).
	 */
	C_df_dlb(++data_label);
	{
		/* -b: only the base name; the program carries this string in
		 * its data, which on small targets must not depend on the path */
		char *name = FileName, *slash;

		if( options['b'] && (slash = strrchr(FileName, '/')) ) name = slash + 1;
		C_rom_scon(name,(arith) strlen(name) + 1);
	}
	AddRequired();
	LLparse();
	C_ms_src((int)LineNumber - 1, FileName);
	if( fp_used ) C_ms_flt();
	C_close();
#ifdef DEBUG
	if( options['I'] ) Info();
#endif /* DEBUG */
	return !err_occurred;
}

#ifdef DEBUG
void LexScan(void)
{
	struct token *tkp = &dot;


	while( LLlex() > 0 )	{
		printf(">>> %s ", symbol2str(tkp->tk_symb));
		switch( tkp->tk_symb )	{
			case IDENT:
				printf("%s\n", tkp->TOK_IDF->id_text);
				break;

			case INTEGER:
				printf("%ld\n", tkp->TOK_INT);
				break;

			case REAL:
				printf("%s\n", tkp->TOK_REL);
				break;

			case STRING:
				printf("'%s'\n", tkp->TOK_STR);
				break;

			default:
				printf("\n");
		}
	}
}
#endif

void AddRequired(void)
{
	struct def *df;
	static struct node maxintnode = { 0, 0, Value, 0, { INTEGER, 0 } };

	/* PROCEDURES */

	/* File handling procedures, Read(ln) & Write(ln) are handled
	 * in the grammar
	 */

	df = Enter("false", D_ENUM, bool_type, 0);
	df->enm_val = 0;
	df->df_flags |= D_SET;
	bool_type->enm_enums = df;
	df->enm_next = Enter("true", D_ENUM, bool_type, 0);
	df->enm_next->enm_val = 1;
	df->df_flags |= D_SET;
	df->enm_next->enm_next = NULL;

	(void) Enter("rewrite", D_PROCEDURE, std_type, R_REWRITE);
	(void) Enter("put", D_PROCEDURE, std_type, R_PUT);
	(void) Enter("reset", D_PROCEDURE, std_type, R_RESET);
	(void) Enter("get", D_PROCEDURE, std_type, R_GET);
	(void) Enter("page", D_PROCEDURE, std_type, R_PAGE);
	(void) Enter("read", D_PROCEDURE, std_type, R_READ);
	(void) Enter("readln", D_PROCEDURE, std_type, R_READLN);
	(void) Enter("write", D_PROCEDURE, std_type, R_WRITE);
	(void) Enter("writeln", D_PROCEDURE, std_type, R_WRITELN);

	/* DYNAMIC ALLOCATION PROCEDURES */
	(void) Enter("new", D_PROCEDURE, std_type, R_NEW);
	(void) Enter("dispose", D_PROCEDURE, std_type, R_DISPOSE);

	/* MISCELLANEOUS PROCEDURE(S) */
	if( !options['s'] ) {
		(void) Enter("halt", D_PROCEDURE, std_type, R_HALT);
		/* Turbo Pascal extensions */
		(void) Enter("inc", D_PROCEDURE, std_type, R_INC);
		(void) Enter("dec", D_PROCEDURE, std_type, R_DEC);
		(void) Enter("exit", D_PROCEDURE, std_type, R_EXIT);
		(void) Enter("break", D_PROCEDURE, std_type, R_BREAK);
		(void) Enter("continue", D_PROCEDURE, std_type, R_CONTINUE);
		(void) Enter("assign", D_PROCEDURE, std_type, R_ASSIGN);
		(void) Enter("assignfile", D_PROCEDURE, std_type, R_ASSIGN);
		(void) Enter("close", D_PROCEDURE, std_type, R_CLOSE);
		(void) Enter("closefile", D_PROCEDURE, std_type, R_CLOSE);
		(void) Enter("randomize", D_PROCEDURE, std_type, R_RANDOMIZE);
		(void) Enter("delete", D_PROCEDURE, std_type, R_DELETE);
		(void) Enter("insert", D_PROCEDURE, std_type, R_INSERT);
		(void) Enter("val", D_PROCEDURE, std_type, R_VAL);
		(void) Enter("str", D_PROCEDURE, std_type, R_STR);
		(void) Enter("setlength", D_PROCEDURE, std_type, R_SETLENGTH);
		(void) Enter("fillchar", D_PROCEDURE, std_type, R_FILLCHAR);
		(void) Enter("fillword", D_PROCEDURE, std_type, R_FILLWORD);
		(void) Enter("filldword", D_PROCEDURE, std_type, R_FILLDWORD);
		(void) Enter("move", D_PROCEDURE, std_type, R_MOVE);
		(void) Enter("erase", D_PROCEDURE, std_type, R_ERASE);
		(void) Enter("rename", D_PROCEDURE, std_type, R_RENAME);
		(void) Enter("append", D_PROCEDURE, std_type, R_APPEND);
		(void) Enter("include", D_PROCEDURE, std_type, R_INCLUDE);
		(void) Enter("exclude", D_PROCEDURE, std_type, R_EXCLUDE);
		(void) Enter("getmem", D_PROCEDURE, std_type, R_GETMEM);
		(void) Enter("freemem", D_PROCEDURE, std_type, R_FREEMEM);
		(void) Enter("sincos", D_PROCEDURE, std_type, R_SINCOS);
		(void) Enter("clrscr", D_PROCEDURE, std_type, R_CLRSCR);
		(void) Enter("gotoxy", D_PROCEDURE, std_type, R_GOTOXY);
		(void) Enter("delay", D_PROCEDURE, std_type, R_DELAY);
		(void) Enter("writestr", D_PROCEDURE, std_type, R_WRITESTR);
		(void) Enter("readstr", D_PROCEDURE, std_type, R_READSTR);
		(void) Enter("decodedate", D_PROCEDURE, std_type, R_DECODEDATE);
		(void) Enter("decodetime", D_PROCEDURE, std_type, R_DECODETIME);
		(void) Enter("divmod", D_PROCEDURE, std_type, R_DIVMOD);
		(void) Enter("settextbuf", D_PROCEDURE, std_type, R_SETTEXTBUF);
	}

	/* TRANSFER PROCEDURES */
	(void) Enter("pack", D_PROCEDURE, std_type, R_PACK);
	(void) Enter("unpack", D_PROCEDURE, std_type, R_UNPACK);

	/* FUNCTIONS */

	/* ARITHMETIC FUNCTIONS */
	(void) Enter("abs", D_FUNCTION, std_type, R_ABS);
	(void) Enter("sqr", D_FUNCTION, std_type, R_SQR);
	(void) Enter("sin", D_FUNCTION, std_type, R_SIN);
	(void) Enter("cos", D_FUNCTION, std_type, R_COS);
	(void) Enter("exp", D_FUNCTION, std_type, R_EXP);
	(void) Enter("ln", D_FUNCTION, std_type, R_LN);
	(void) Enter("sqrt", D_FUNCTION, std_type, R_SQRT);
	(void) Enter("arctan", D_FUNCTION, std_type, R_ARCTAN);

	/* TRANSFER FUNCTIONS */
	(void) Enter("trunc", D_FUNCTION, std_type, R_TRUNC);
	(void) Enter("round", D_FUNCTION, std_type, R_ROUND);

	/* ORDINAL FUNCTIONS */
	(void) Enter("ord", D_FUNCTION, std_type, R_ORD);
	(void) Enter("chr", D_FUNCTION, std_type, R_CHR);
	(void) Enter("succ", D_FUNCTION, std_type, R_SUCC);
	(void) Enter("pred", D_FUNCTION, std_type, R_PRED);

	/* BOOLEAN FUNCTIONS */
	(void) Enter("odd", D_FUNCTION, std_type, R_ODD);
	(void) Enter("eof", D_FUNCTION, std_type, R_EOF);
	(void) Enter("eoln", D_FUNCTION, std_type, R_EOLN);

	/* Turbo Pascal string and array functions.  "string" is the
	 * predefined string[255]; -c already gives the identifier the
	 * C-string meaning, so the Turbo type is not entered then.
	 */
	if( !options['s'] && !options['c'] ) {
		turbo_string255_type = turbo_string_type(255);
		(void) Enter("string", D_TYPE, turbo_string255_type, 0);
		(void) Enter("shortstring", D_TYPE, turbo_string255_type, 0);
		(void) Enter("ansistring", D_TYPE, turbo_string255_type, 0);
		(void) Enter("widestring", D_TYPE, turbo_string255_type, 0);
		(void) Enter("unicodestring", D_TYPE, turbo_string255_type, 0);
		(void) Enter("utf8string", D_TYPE, turbo_string255_type, 0);
		(void) Enter("rawbytestring", D_TYPE, turbo_string255_type, 0);
		(void) Enter("tstringarray", D_TYPE, dyn_array_type(turbo_string255_type), 0);
		(void) Enter("tstringdynarray", D_TYPE, dyn_array_type(turbo_string255_type), 0);
		(void) Enter("length", D_FUNCTION, std_type, R_LENGTH);
	}
	if( !options['s'] ) {
		/* Turbo Pascal high()/low() of an array, string, subrange or
		 * other ordinal type; the bound is a compile-time constant.
		 */
		(void) Enter("high", D_FUNCTION, std_type, R_HIGH);
		(void) Enter("low", D_FUNCTION, std_type, R_LOW);
		(void) Enter("sizeof", D_FUNCTION, std_type, R_SIZEOF);
		(void) Enter("random", D_FUNCTION, std_type, R_RANDOM);
		(void) Enter("inttostr", D_FUNCTION, std_type, R_INTTOSTR);
		(void) Enter("copy", D_FUNCTION, std_type, R_COPY);
		(void) Enter("pos", D_FUNCTION, std_type, R_POS);
		(void) Enter("upcase", D_FUNCTION, std_type, R_UPCASE);
		(void) Enter("lowercase", D_FUNCTION, std_type, R_LOWERCASE);
		(void) Enter("strtoint", D_FUNCTION, std_type, R_STRTOINT);
		(void) Enter("concat", D_FUNCTION, std_type, R_CONCAT);
		(void) Enter("floor", D_FUNCTION, std_type, R_FLOOR);
		(void) Enter("ceil", D_FUNCTION, std_type, R_CEIL);
		(void) Enter("power", D_FUNCTION, std_type, R_POWER);
		(void) Enter("min", D_FUNCTION, std_type, R_MIN);
		(void) Enter("max", D_FUNCTION, std_type, R_MAX);
		(void) Enter("paramstr", D_FUNCTION, std_type, R_PARAMSTR);
		(void) Enter("paramcount", D_FUNCTION, std_type, R_PARAMCOUNT);
		(void) Enter("gettickcount64", D_FUNCTION, std_type, R_GETTICKCOUNT64);
		(void) Enter("gettickcount", D_FUNCTION, std_type, R_GETTICKCOUNT64);
		(void) Enter("strtointdef", D_FUNCTION, std_type, R_STRTOINTDEF);
		(void) Enter("format", D_FUNCTION, std_type, R_FORMAT);
		(void) Enter("frac", D_FUNCTION, std_type, R_FRAC);
		(void) Enter("int", D_FUNCTION, std_type, R_INT);
		(void) Enter("arctan2", D_FUNCTION, std_type, R_ARCTAN2);
		(void) Enter("log10", D_FUNCTION, std_type, R_LOG10);
		(void) Enter("log2", D_FUNCTION, std_type, R_LOG2);
		(void) Enter("inttohex", D_FUNCTION, std_type, R_INTTOHEX);
		(void) Enter("floattostr", D_FUNCTION, std_type, R_FLOATTOSTR);
		(void) Enter("strtofloat", D_FUNCTION, std_type, R_STRTOFLOAT);
		(void) Enter("trim", D_FUNCTION, std_type, R_TRIM);
		(void) Enter("trimleft", D_FUNCTION, std_type, R_TRIMLEFT);
		(void) Enter("trimright", D_FUNCTION, std_type, R_TRIMRIGHT);
		(void) Enter("stringofchar", D_FUNCTION, std_type, R_STRINGOFCHAR);
		(void) Enter("dupestring", D_FUNCTION, std_type, R_DUPESTRING);
		(void) Enter("numb2usa", D_FUNCTION, std_type, R_NUMB2USA);
		(void) Enter("now", D_FUNCTION, std_type, R_NOW);
		(void) Enter("date", D_FUNCTION, std_type, R_DATE);
		(void) Enter("time", D_FUNCTION, std_type, R_TIME);
		(void) Enter("encodedate", D_FUNCTION, std_type, R_ENCODEDATE);
		(void) Enter("encodetime", D_FUNCTION, std_type, R_ENCODETIME);
		(void) Enter("dayofweek", D_FUNCTION, std_type, R_DAYOFWEEK);
		(void) Enter("formatdatetime", D_FUNCTION, std_type, R_FORMATDATETIME);
		(void) Enter("degtorad", D_FUNCTION, std_type, R_DEGTORAD);
		(void) Enter("radtodeg", D_FUNCTION, std_type, R_RADTODEG);
		(void) Enter("arcsin", D_FUNCTION, std_type, R_ARCSIN);
		(void) Enter("arccos", D_FUNCTION, std_type, R_ARCCOS);
		(void) Enter("tan", D_FUNCTION, std_type, R_TAN);
		(void) Enter("intpower", D_FUNCTION, std_type, R_INTPOWER);
		(void) Enter("sum", D_FUNCTION, std_type, R_SUM);
		(void) Enter("ioresult", D_FUNCTION, std_type, R_IORESULT);
		(void) Enter("keypressed", D_FUNCTION, std_type, R_KEYPRESSED);
		(void) Enter("readkey", D_FUNCTION, std_type, R_READKEY);
		(void) Enter("stringreplace", D_FUNCTION, std_type, R_STRINGREPLACE);
		(void) Enter("leftstr", D_FUNCTION, std_type, R_LEFTSTR);
		(void) Enter("rightstr", D_FUNCTION, std_type, R_RIGHTSTR);
		(void) Enter("assigned", D_FUNCTION, std_type, R_ASSIGNED);
		(void) Enter("trystrtoint", D_FUNCTION, std_type, R_TRYSTRTOINT);
		(void) Enter("fileexists", D_FUNCTION, std_type, R_FILEEXISTS);
		(void) Enter("bsfdword", D_FUNCTION, std_type, R_BSF);
		(void) Enter("bsfqword", D_FUNCTION, std_type, R_BSF);
		(void) Enter("bsrdword", D_FUNCTION, std_type, R_BSR);
		(void) Enter("bsrqword", D_FUNCTION, std_type, R_BSR);
		(void) Enter("sign", D_FUNCTION, std_type, R_SIGN);
		(void) Enter("posex", D_FUNCTION, std_type, R_POSEX);
		(void) Enter("textfile", D_TYPE, text_type, 0);
		(void) Enter("comp", D_TYPE, real_type, 0);
		(void) Enter("tintegerarray", D_TYPE, dyn_array_type(int_type), 0);
		(void) Enter("tintegerdynarray", D_TYPE, dyn_array_type(int_type), 0);
		(void) Enter("tlongintdynarray", D_TYPE, dyn_array_type(int_type), 0);
		(void) Enter("tint64dynarray", D_TYPE, dyn_array_type(int_type), 0);
		(void) Enter("trealarray", D_TYPE, dyn_array_type(real_type), 0);
		(void) Enter("tdoublearray", D_TYPE, dyn_array_type(real_type), 0);
		(void) Enter("tdoubledynarray", D_TYPE, dyn_array_type(real_type), 0);
		(void) Enter("tsingledynarray", D_TYPE, dyn_array_type(real_type), 0);
		(void) Enter("trealdynarray", D_TYPE, dyn_array_type(real_type), 0);
		(void) Enter("tbooleandynarray", D_TYPE, dyn_array_type(bool_type), 0);
		(void) Enter("tchardynarray", D_TYPE, dyn_array_type(char_type), 0);
		/* Turbo Pascal's subranges of integer and scalar aliases */
		{
			struct type *byte_tp = int_subrange_type(0, 255);
			struct type *shortint_tp = int_subrange_type(-128, 127);
			struct type *smallint_tp = int_subrange_type(
				-max_int > -32768 ? -max_int : -32768,
				max_int < 32767 ? max_int : 32767);
			struct type *word_tp = int_subrange_type(0, 65535);
			struct type *uint32_tp = int_subrange_type(0, max_int);
			gen_pointer_type = construct_type(T_POINTER, void_type);
			(void) Enter("pointer", D_TYPE, gen_pointer_type, 0);
			(void) Enter("pchar", D_TYPE, construct_type(T_POINTER, char_type), 0);
			(void) Enter("pansichar", D_TYPE, construct_type(T_POINTER, char_type), 0);
			(void) Enter("pbyte", D_TYPE, construct_type(T_POINTER, byte_tp), 0);
			(void) Enter("pboolean", D_TYPE, construct_type(T_POINTER, bool_type), 0);
			(void) Enter("pinteger", D_TYPE, construct_type(T_POINTER, int_type), 0);
			(void) Enter("pshortint", D_TYPE, construct_type(T_POINTER, shortint_tp), 0);
			(void) Enter("pint8", D_TYPE, construct_type(T_POINTER, shortint_tp), 0);
			(void) Enter("psmallint", D_TYPE, construct_type(T_POINTER, smallint_tp), 0);
			(void) Enter("pint16", D_TYPE, construct_type(T_POINTER, smallint_tp), 0);
			(void) Enter("pword", D_TYPE, construct_type(T_POINTER, word_tp), 0);
			(void) Enter("puint16", D_TYPE, construct_type(T_POINTER, word_tp), 0);
			(void) Enter("puint32", D_TYPE, construct_type(T_POINTER, uint32_tp), 0);
			(void) Enter("plongword", D_TYPE, construct_type(T_POINTER, uint32_tp), 0);
			(void) Enter("pcardinal", D_TYPE, construct_type(T_POINTER, uint32_tp), 0);
			(void) Enter("pdword", D_TYPE, construct_type(T_POINTER, uint32_tp), 0);
			(void) Enter("pnativeint", D_TYPE, construct_type(T_POINTER, int_type), 0);
			(void) Enter("pnativeuint", D_TYPE, construct_type(T_POINTER, uint32_tp), 0);
			(void) Enter("psingle", D_TYPE, construct_type(T_POINTER, real_type), 0);
			(void) Enter("pdouble", D_TYPE, construct_type(T_POINTER, real_type), 0);
			(void) Enter("pextended", D_TYPE, construct_type(T_POINTER, real_type), 0);
			if (turbo_string255_type)
				(void) Enter("pstring", D_TYPE, construct_type(T_POINTER, turbo_string255_type), 0);
			(void) Enter("tbytes", D_TYPE, dyn_array_type(byte_tp), 0);
			(void) Enter("tbytedynarray", D_TYPE, dyn_array_type(byte_tp), 0);
			(void) Enter("tworddynarray", D_TYPE, dyn_array_type(word_tp), 0);
			(void) Enter("tdworddynarray", D_TYPE, dyn_array_type(uint32_tp), 0);
			(void) Enter("tcardinaldynarray", D_TYPE, dyn_array_type(uint32_tp), 0);
			(void) Enter("byte", D_TYPE, byte_tp, 0);
			(void) Enter("uint8", D_TYPE, byte_tp, 0);
			(void) Enter("shortint", D_TYPE, shortint_tp, 0);
			(void) Enter("int8", D_TYPE, shortint_tp, 0);
			(void) Enter("smallint", D_TYPE, smallint_tp, 0);
			(void) Enter("int16", D_TYPE, smallint_tp, 0);
			(void) Enter("word", D_TYPE, word_tp, 0);
			(void) Enter("uint16", D_TYPE, word_tp, 0);
			(void) Enter("longword", D_TYPE, uint32_tp, 0);
			(void) Enter("cardinal", D_TYPE, uint32_tp, 0);
			(void) Enter("dword", D_TYPE, uint32_tp, 0);
			(void) Enter("uint32", D_TYPE, uint32_tp, 0);
		}
		(void) Enter("int32", D_TYPE, int_type, 0);
		(void) Enter("nativeuint", D_TYPE, int_subrange_type(0, max_int), 0);
		(void) Enter("nativeint", D_TYPE, int_type, 0);
		(void) Enter("sizeint", D_TYPE, int_type, 0);
		(void) Enter("sizeuint", D_TYPE, int_subrange_type(0, max_int), 0);
		(void) Enter("single", D_TYPE, real_type, 0);
		(void) Enter("double", D_TYPE, real_type, 0);
		(void) Enter("extended", D_TYPE, real_type, 0);
		(void) Enter("currency", D_TYPE, real_type, 0);
		(void) Enter("tdatetime", D_TYPE, real_type, 0);
		(void) Enter("ansichar", D_TYPE, char_type, 0);
		(void) Enter("widechar", D_TYPE, char_type, 0);
	}

	/* TYPES */
	(void) Enter("char", D_TYPE, char_type, 0);
	(void) Enter("integer", D_TYPE, int_type, 0);
	(void) Enter("real", D_TYPE, real_type, 0);
	(void) Enter("boolean", D_TYPE, bool_type, 0);
	(void) Enter("text", D_TYPE, text_type, 0);
	(void) Enter("(void)", D_TYPE, void_type, 0);

	if( options['d'] )
		(void) Enter("long", D_TYPE, long_type, 0);
	/* Turbo Pascal longint: the widest integer type at hand, which is
	 * integer itself on targets with 32-bit integers.
	 */
	if( !options['s'] ) {
		struct type *wide_int = (int_size < 4 && options['d']) ? long_type : int_type;
		struct type *pwide_int = construct_type(T_POINTER, wide_int);
		(void) Enter("longint", D_TYPE, wide_int, 0);
		(void) Enter("plongint", D_TYPE, pwide_int, 0);
		(void) Enter("int64", D_TYPE, wide_int, 0);
		(void) Enter("pint64", D_TYPE, pwide_int, 0);
		(void) Enter("uint64", D_TYPE, wide_int, 0);
		(void) Enter("puint64", D_TYPE, pwide_int, 0);
		(void) Enter("qword", D_TYPE, wide_int, 0);
		(void) Enter("pqword", D_TYPE, pwide_int, 0);
		(void) Enter("ptrint", D_TYPE, wide_int, 0);
		(void) Enter("ptruint", D_TYPE, wide_int, 0);
		/* Predeclared stderr text file bound to fd 2 in libpc */
		df = define(str2idf("stderr", 0), CurrentScope, D_VARIABLE);
		df->df_type = text_type;
		df->df_flags |= (D_SET | D_USED | D_NOREG | D_TCINIT);
		df->var_name = "_pstderr";
	}
	if( options['c'] )
		(void) Enter("string", D_TYPE, string_type, 0);

	/* DIRECTIVES */
	(void) Enter("forward", D_FORWARD, error_type, 0);
	(void) Enter("extern", D_EXTERN, error_type, 0);

	/* CONSTANTS */
	/* nil is TOKEN and thus part of the grammar */

	maxintnode.nd_type = int_type;
	maxintnode.nd_INT = max_int;		/* defined in cstoper.c */
	df = define(str2idf("maxint", 0), CurrentScope, D_CONST);
	df->df_type = int_type;
	df->con_const = &maxintnode;
	df->df_flags |= D_SET;
#ifdef DBSYMTAB
	if (options['g']) stb_string(df, D_CONST);
#endif /* DBSYMTAB */
	if( !options['s'] ) {
		static struct real pireal_neg = { "-3.14159265358979323846", 0, 0 };
		static struct real pireal = { "3.14159265358979323846", 0, 0 };
		static struct node pinode = { 0, 0, Value, 0, { REAL, 0 } };
		df = define(str2idf("maxlongint", 0), CurrentScope, D_CONST);
		df->df_type = int_type;
		df->con_const = &maxintnode;
		df->df_flags |= D_SET;

		pireal.r_inverse = &pireal_neg;
		pireal_neg.r_inverse = &pireal;
		pinode.nd_type = real_type;
		pinode.nd_token.tk_data.tk_real = &pireal;
		df = define(str2idf("pi", 0), CurrentScope, D_CONST);
		df->df_type = real_type;
		df->con_const = &pinode;
		df->df_flags |= D_SET;
		{
			static struct node lfnode = { 0, 0, Value, 0, { STRING, 0 } };
			lfnode.nd_type = char_type;
			lfnode.nd_INT = '\n';
			df = define(str2idf("lineending", 0), CurrentScope, D_CONST);
			df->df_type = char_type;
			df->con_const = &lfnode;
			df->df_flags |= D_SET;
		}
		{
			static struct real maxd_neg = { "-1.7976931348623157e+308", 0, 0 };
			static struct real maxd = { "1.7976931348623157e+308", 0, 0 };
			static struct node maxdnode = { 0, 0, Value, 0, { REAL, 0 } };
			static struct real mind_neg = { "-2.2250738585072014e-308", 0, 0 };
			static struct real mind = { "2.2250738585072014e-308", 0, 0 };
			static struct node mindnode = { 0, 0, Value, 0, { REAL, 0 } };
			maxd.r_inverse = &maxd_neg;
			maxd_neg.r_inverse = &maxd;
			maxdnode.nd_type = real_type;
			maxdnode.nd_token.tk_data.tk_real = &maxd;
			df = define(str2idf("maxdouble", 0), CurrentScope, D_CONST);
			df->df_type = real_type;
			df->con_const = &maxdnode;
			df->df_flags |= D_SET;
			df = define(str2idf("maxextended", 0), CurrentScope, D_CONST);
			df->df_type = real_type;
			df->con_const = &maxdnode;
			df->df_flags |= D_SET;

			mind.r_inverse = &mind_neg;
			mind_neg.r_inverse = &mind;
			mindnode.nd_type = real_type;
			mindnode.nd_token.tk_data.tk_real = &mind;
			df = define(str2idf("mindouble", 0), CurrentScope, D_CONST);
			df->df_type = real_type;
			df->con_const = &mindnode;
			df->df_flags |= D_SET;
		}
		{
			/* SysUtils TReplaceFlags = set of (rfReplaceAll, rfIgnoreCase) */
			struct type *rf_enum = standard_type(T_ENUMERATION, word_align, word_size);
			struct def *d1 = Enter("rfreplaceall", D_ENUM, rf_enum, 0);
			struct def *d2 = Enter("rfignorecase", D_ENUM, rf_enum, 0);
			d1->enm_val = 0; d1->df_flags |= D_SET;
			d2->enm_val = 1; d2->df_flags |= D_SET;
			d1->enm_next = d2; d2->enm_next = NULL;
			rf_enum->enm_enums = d1;
			rf_enum->enm_ncst = 2;
			rf_enum->tp_psize = rf_enum->tp_palign = 1;
			(void) Enter("treplaceflags", D_TYPE, set_type(rf_enum, 0), 0);
		}
#ifdef DBSYMTAB
		if (options['g']) stb_string(df, D_CONST);
#endif /* DBSYMTAB */
	}
}

#ifdef DEBUG
	int cntlines;

void Info(void)
{
	extern int cnt_def, cnt_node, cnt_paramlist, cnt_type, cnt_scope,
			cnt_scopelist, cnt_tmpvar, cnt_withdesig,
			cnt_case_hdr, cnt_case_entry;

	printf("\
%6d def\n%6d node\n%6d paramlist\n%6d type\n%6d scope\n%6d scopelist\n\
%6d lab\n%6d tmpvar\n%6d withdesig\n%6d casehdr\n%6d caseentry\n",
cnt_def, cnt_node, cnt_paramlist, cnt_type, cnt_scope, cnt_scopelist, cnt_lab, cnt_tmpvar, cnt_withdesig, cnt_case_hdr, cnt_case_entry);
printf("\nNumber of lines read: %d\n", cntlines);
}
#endif
