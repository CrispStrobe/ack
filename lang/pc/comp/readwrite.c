/* R E A D ( L N )   &   W R I T E ( L N ) */

#include	<stdio.h>
#include    "parameters.h"
#include	"debug.h"

#include	<stdlib.h>
#include	<assert.h>
#include	<em.h>

#include	"LLlex.h"
#include	"def.h"
#include	"enter.h"
#include	"main.h"
#include	"misc.h"
#include	"node.h"
#include	"scope.h"
#include	"type.h"
#include	"const.h"
#include	"code.h"
#include	"tmpvar.h"
#include	"chk_expr.h"
#include	"typequiv.h"
#include	"error.h"
#include	"readwrite.h"
#include	"lookup.h"


/* DEBUG */
#include	"idf.h"




/* Internal function prototypes */
static int ChkWriteParameter(struct type *, struct node *, char *);
static void CodeRead(struct node *, struct node *);
static void CodeRead(struct node *, struct node *);
static void CodeReadln(struct node *);
static void CodeWrite(struct node *, struct node *);
static void CodeWriteln(struct node *);

/* ISO 7185 6.9.1/6.9.3: the file designator of read/write is evaluated
 * once.  A designator that is not a plain variable (f[i+j], p^.f) is
 * evaluated at its first use and its address kept in a temporary.
 */
static struct node *cached_file;
static arith cached_off;

static void FileAddr(struct node *file)
{
	if (file == cached_file)
	{
		CodeAddrFromTmp(cached_off);
		return;
	}
	CodeDAddress(file);
	if (!cached_file && file->nd_class != Def && !err_occurred)
	{
		cached_file = file;
		cached_off = NewPtr(0);
		C_dup(pointer_size);
		CodeAddrToTmp(cached_off);
	}
}

static void UncacheFile(void)
{
	if (cached_file)
	{
		FreePtr(cached_off);
		cached_file = 0;
	}
}

static void DoChkRead(struct node *);
static void DoChkReadln(struct node *);
static void DoChkWrite(struct node *);
static void DoChkWriteln(struct node *);

void ChkRead(struct node *arg) { DoChkRead(arg); UncacheFile(); }
void ChkReadln(struct node *arg) { DoChkReadln(arg); UncacheFile(); }
void ChkWrite(struct node *arg) { DoChkWrite(arg); UncacheFile(); }
void ChkWriteln(struct node *arg) { DoChkWriteln(arg); UncacheFile(); }

static void DoChkRead(struct node *arg)
{
	struct node *file;
	char *name = "read";
	char *message, buff[80];


	if( !arg )	{
		error("\"%s\": variable-access expected", name);
		return;
	}
	assert(arg->nd_symb == ',');

	if( arg->nd_left->nd_type->tp_fund == T_FILE )	{
		file = arg->nd_left;
		arg = arg->nd_right;
		if( !arg )	{
			error("\"%s\": variable-access expected", name);
			return;
		}
		MarkUsed(file);
	}
	else if( !(file = ChkStdInOut(name, 0)) )
		return;

	while( arg )	{
		assert(arg->nd_symb == ',');

		if( file->nd_type != text_type )	{
					/* real var & file of integer */
			if( !TstAssCompat(arg->nd_left->nd_type,
					BaseType(file->nd_type->next)) ) {
				node_error(arg->nd_left,
					"\"%s\": illegal parameter type",name);
				return;
			}
			else if( (BaseType(file->nd_type->next) == long_type
				    && arg->nd_left->nd_type == int_type)
				||
				(BaseType(file->nd_type->next) == int_type
				    && arg->nd_left->nd_type == long_type) ) {
			    if( int_size != long_size ) {
				 node_error(arg->nd_left,
					"\"%s\": longs and integers have different sizes",name);
				    return;
			    }
			    else node_warning(arg->nd_left,
					"\"%s\": mixture of longs and integers", name);
			}
		}
		else if( !(BaseType(arg->nd_left->nd_type)->tp_fund &
					( T_CHAR | T_NUMERIC )) &&
					!IsTurboString(BaseType(arg->nd_left->nd_type)) &&
					!IsCharArray(BaseType(arg->nd_left->nd_type)) &&
					!( !options['s'] && BaseType(arg->nd_left->nd_type) == bool_type ) )	{
			node_error(arg->nd_left,
					"\"%s\": illegal parameter type",name);
			return;
		}
		message = ChkAllowedVar(arg->nd_left, 1);
		if( message ) {
			sprintf(buff,"\"%%s\": %s can't be a variable parameter",
							    message);
			node_error(arg->nd_left, buff, name);
			return;
		}

		CodeRead(file, arg->nd_left);
		arg = arg->nd_right;
	}
}

static void DoChkReadln(struct node *arg)
{
	struct node *file;
	char *name = "readln";
	char *message, buff[80];


	if( !arg )	{
		if( !(file = ChkStdInOut(name, 0)) )
			return;
		else	{
			CodeReadln(file);
			return;
		}
	}

	assert(arg->nd_symb == ',');

	if( arg->nd_left->nd_type->tp_fund == T_FILE )	{
		if( arg->nd_left->nd_type != text_type )	{
			node_error(arg->nd_left,
					"\"%s\": textfile expected", name);
			return;
		}
		else	{
			file = arg->nd_left;
			arg = arg->nd_right;
			MarkUsed(file);
		}
	}
	else if( !(file = ChkStdInOut(name, 0)) )
		return;

	while( arg )	{
		assert(arg->nd_symb == ',');

		if( !(BaseType(arg->nd_left->nd_type)->tp_fund &
					( T_CHAR | T_NUMERIC )) &&
					!IsTurboString(BaseType(arg->nd_left->nd_type)) &&
					!IsCharArray(BaseType(arg->nd_left->nd_type)) &&
					!( !options['s'] && BaseType(arg->nd_left->nd_type) == bool_type ) )	{
			node_error(arg->nd_left,
					"\"%s\": illegal parameter type",name);
			return;
		}
		message = ChkAllowedVar(arg->nd_left, 1);
		if( message ) {
			sprintf(buff,"\"%%s\": %s can't be a variable parameter",
							    message);
			node_error(arg->nd_left, buff, name);
			return;
		}
		CodeRead(file, arg->nd_left);
		arg = arg->nd_right;
	}
	CodeReadln(file);
}

static void DoChkWrite(struct node *arg)
{
	struct node *left, *expp, *file;
	char *name = "write";

	if( !arg )	{
		error("\"%s\": variable-access expected", name);
		return;
	}
	assert(arg->nd_symb == ',');
	assert(arg->nd_left->nd_symb == ':');

	left = arg->nd_left;
	expp = left->nd_left;

	if( expp->nd_type->tp_fund == T_FILE )	{
		if( left->nd_right )	{
			node_error(expp,
			       "\"%s\": filevariable can't have a width",name);
			return;
		}
		file = expp;
		MarkUsed(file);
		arg = arg->nd_right;
		if( !arg )	{
			error("\"%s\": expression expected", name);
			return;
		}
	}
	else if( !(file = ChkStdInOut(name, 1)) )
		return;

	while( arg )	{
		assert(arg->nd_symb == ',');

		if( !ChkWriteParameter(file->nd_type, arg->nd_left, name) )
			return;

		CodeWrite(file, arg->nd_left);
		arg = arg->nd_right;
	}
}

static void DoChkWriteln(struct node *arg)
{
	struct node *left, *expp, *file;
	char *name = "writeln";

	if( !arg )	{
		if( !(file = ChkStdInOut(name, 1)) )
			return;
		else	{
			CodeWriteln(file);
			return;
		}
	}

	assert(arg->nd_symb == ',');
	assert(arg->nd_left->nd_symb == ':');

	left = arg->nd_left;
	expp = left->nd_left;

	if( expp->nd_type->tp_fund == T_FILE )	{
		if( expp->nd_type != text_type )	{
			node_error(expp, "\"%s\": textfile expected", name);
			return;
		}
		if( left->nd_right )	{
			node_error(expp,
			      "\"%s\": filevariable can't have a width", name);
			return;
		}
		file = expp;
		MarkUsed(file);
		arg = arg->nd_right;
	}
	else if( !(file = ChkStdInOut(name, 1)) )
		return;

	while( arg )	{
		assert(arg->nd_symb == ',');

		if( !ChkWriteParameter(text_type, arg->nd_left, name) )
			return;

		CodeWrite(file, arg->nd_left);
		arg = arg->nd_right;
	}
	CodeWriteln(file);
}

static int ChkWriteParameter(struct type *filetype, struct node *arg, char *name)
{
	struct type *tp;
	char *mess = "illegal write parameter";

	assert(arg->nd_symb == ':');

	tp = BaseType(arg->nd_left->nd_type);

	if( filetype == text_type )	{
		if( !(tp == bool_type ||
				tp->tp_fund & (T_CHAR | T_NUMERIC | T_STRING | T_ENUMERATION) ||
				IsString(tp) || IsTurboString(tp) ||
				(!options['s'] && tp->tp_fund == T_STRINGCONST) ||
				IsCharArray(tp) ||
				(!options['s'] && tp->tp_fund == T_POINTER
				 && PointedtoType(tp) == char_type)) )	{
			node_error(arg->nd_left, "\"%s\": %s", name, mess);
			return 0;
		}
	}
	else	{
		if( !TstAssCompat(BaseType(filetype->next), tp) )	{
			node_error(arg->nd_left, "\"%s\": %s", name, mess);
			return 0;
		}
		if( arg->nd_right )	{
			node_error(arg->nd_left, "\"%s\": %s", name, mess);
			return 0;
		}
		else
			return 1;
	}

	/* Here we have a text-file */

	if( (arg = arg->nd_right) !=0 )	{
		/* Total width */

		assert(arg->nd_symb == ':');
		if( BaseType(arg->nd_left->nd_type) != int_type )	{
			node_error(arg->nd_left, "\"%s\": %s", name, mess);
			return 0;
		}
	}
	else
		return 1;

	if( (arg = arg->nd_right)!=0 )	{
		/* Fractional Part */

		assert(arg->nd_symb == ':');
		if( tp != real_type )	{
			node_error(arg->nd_left, "\"%s\": %s", name, mess);
			return 0;
		}
		if( BaseType(arg->nd_left->nd_type) != int_type )	{
			node_error(arg->nd_left, "\"%s\": %s", name, mess);
			return 0;
		}
	}
	return 1;
}

struct node *ChkStdInOut(char *name, int st_out)
{
	struct def *df;
	struct node *nd;

	if( !options['s'] && (df = st_out ? StdOutputDef : StdInputDef) != 0 )	{
		nd = MkLeaf(Def, &dot);
		nd->nd_def = df;
		nd->nd_type = df->df_type;
		df->df_flags |= D_USED;
		return nd;
	}

	if( !(df = lookup(str2idf(st_out ? output : input, 0),
			    GlobalScope, D_INUSE)) ||
			!(df->df_flags & D_PROGPAR) )	{
		error("\"%s\": standard input/output not defined", name);
		return NULLNODE;
	}

	nd = MkLeaf(Def, &dot);
	nd->nd_def = df;
	nd->nd_type = df->df_type;
	df->df_flags |= D_USED;

	return nd;
}

static void CodeRead(struct node *file, struct node *arg)
{
	struct type *tp = BaseType(arg->nd_type);

	if( err_occurred ) return;

	if ( file->nd_type == text_type && IsTurboString(tp) )
	{
		/* readln(f, s): _rds(f, s, capacity) reads the rest of the line
		 * into the string, truncating at its capacity. */
		C_loc(TurboStringCap(tp));
		CodeDAddress(arg);
		FileAddr(file);
		C_cal("_rds");
		C_asp(2 * pointer_size + int_size);
		return;
	}

	if ( file->nd_type == text_type && IsCharArray(tp) )
	{
		/* read/readln into packed or unpacked array[lo..hi] of char */
		FileAddr(file);
		CodeDAddress(arg);
		C_loc(IsCharArray(tp));
		C_cal(IsPacked(tp) ? "_rdpa" : "_rdca");
		C_asp(2 * pointer_size + int_size);
		return;
	}

	FileAddr(file);

	if( file->nd_type == text_type )	{
		switch( tp->tp_fund )	{
			case T_CHAR:
				C_cal("_rdc");
				break;

			case T_INTEGER:
				C_cal("_rdi");
				break;

			case T_LONG:
				C_cal("_rdl");
				break;

			case T_REAL:
				C_cal("_rdr");
				break;

			case T_ENUMERATION:
				if (tp == bool_type)
				{
					C_cal("_rdb");
					break;
				}
				/* fall through */

			default:
				crash("(CodeRead)");
				UNREACHABLE_CODE;
		}
		C_asp(pointer_size);
		C_lfr(tp->tp_size);
		RangeCheck(arg->nd_type, file->nd_type->next);
		CodeDStore(arg);
	}
	else	{
		/* Keep the address of the file on the stack */
		C_dup(pointer_size);

		C_cal("_wdw");
		C_asp(pointer_size);
		C_lfr(pointer_size);

		{
			arith sz = file->nd_type->next->tp_psize;
			if (sz % word_size != 0 && word_size % sz != 0)
				sz = file->nd_type->next->tp_size;
			C_loi(sz);
		}
		RangeCheck(arg->nd_type, file->nd_type->next);
		if( tp == real_type ) {
		    if( BaseType(file->nd_type->next) == int_type ||
			BaseType(file->nd_type->next) == long_type )
			    Int2Real(file->nd_type->next->tp_psize);
		}

		CodeDStore(arg);
		C_cal("_get");
		C_asp(pointer_size);
	}
}

static void CodeReadln(struct node *file)
{
	if( err_occurred ) return;

	FileAddr(file);
	C_cal("_rln");
	C_asp(pointer_size);
}

extern arith sfr_base;

static void CodeWrite(struct node *file, struct node *arg)
{
	int width = 0;
	arith nbpars = pointer_size;
	struct node *expp = arg->nd_left;
	struct node *right = arg->nd_right;
	struct type *tp = BaseType(expp->nd_type);
	arith stmp = 0;
	int turbo = 0;
	int wordw = 0;	/* a Word, written unsigned (_wsu) */

	if( err_occurred ) return;

	FileAddr(file);
	CodePExpr(expp);

	/* Word (0..65535) where Integer has 16 bits: written unsigned
	 * (libpc wru.c), not as a negative Integer */
	if( file->nd_type == text_type && tp == int_type && int_size == 2
	    && expp->nd_type->tp_fund == T_SUBRANGE
	    && expp->nd_type->sub_ub > max_int )	{
		wordw = 1;
	}

	if( file->nd_type == text_type )	{
		if( IsTurboString(tp) )
		{
			/* A Turbo Pascal string keeps its length in element 0
			 * and the characters in the elements after it, so save
			 * the address, and write those characters. */
			turbo = 1;
			stmp = NewPtr(0);
			CodeAddrToTmp(stmp);
			nbpars += pointer_size + int_size;
		}
		else if( tp->tp_fund & (T_ARRAY | T_STRINGCONST) )	{
			arith slen = IsString(tp);
			if( !slen && IsCharArray(tp) )
				slen = IsCharArray(tp);
			C_loc(slen);
			nbpars += pointer_size + int_size;
		}
		else nbpars += tp->tp_size;

		if( turbo )
		{
			CodeAddrFromTmp(stmp);
			C_adp((arith) 1);	/* the characters */
			CodeAddrFromTmp(stmp);
			C_loi((arith) 1);	/* the length */
		}

		if( right )	{
			width = 1;
			CodePExpr(right->nd_left);
			nbpars += int_size;
			right = right->nd_right;
		}
		else if( options['T'] && sfr_base
			 && (tp->tp_fund & (T_INTEGER | T_LONG | T_ENUMERATION)) )	{
			/* Turbo51 (-T on the 8051 targets): a number, an
			 * enumeration or a Boolean (_wsbt: TRUE, FALSE) takes as
			 * many characters as it needs, as in Turbo Pascal (not
			 * ISO's default widths) */
			width = 1;
			C_loc((arith) 0);
			nbpars += int_size;
		}
		else if( wordw )	{
			/* (an Integer's default width: 6 digits and sign) */
			width = 1;
			C_loc((arith) 6);
			nbpars += int_size;
		}

		switch( tp->tp_fund )	{
			case T_ENUMERATION:	/* boolean or another enumeration */
				if (tp == bool_type)
					C_cal(options['T'] && sfr_base ? "_wsbt"
					      : width ? "_wsb" : "_wrb");
				else
					/* Turbo Pascal writes an enumerated value as
					 * its ordinal number */
					C_cal(width ? "_wsi" : "_wri");
				break;

			case T_CHAR:
				C_cal(width ? "_wsc" : "_wrc");
				break;

			case T_INTEGER:
				C_cal(wordw ? "_wsu" : width ? "_wsi" : "_wri");
				break;

			case T_LONG:
				C_cal(width ? "_wsl" : "_wrl");
				break;

			case T_REAL:
				if( right )	{
					CodePExpr(right->nd_left);
					nbpars += int_size;
					C_cal("_wrf");
				}
				else C_cal(width ? "_wsr" : "_wrr");
				break;

			case T_ARRAY:
				if( IsCharArray(tp) && !IsPacked(tp) )
					C_cal(width ? "_wsca" : "_wrca");
				else
					C_cal(width ? "_wss" : "_wrs");
				break;

			case T_STRINGCONST:
				C_cal(width ? "_wss" : "_wrs");
				break;

			case T_STRING:
			case T_POINTER:
				C_cal(width ? "_wsz" : "_wrz");
				break;

			default:
				crash("(CodeWrite)");
				UNREACHABLE_CODE;
		}
		C_asp(nbpars);
		if( turbo )
			FreePtr(stmp);
	}
	else	{
		arith sz = file->nd_type->next->tp_psize;

		if( file->nd_type->next == real_type && tp == int_type )
			Int2Real(int_size);
		else if( file->nd_type->next == real_type && tp == long_type )
			Int2Real(long_size);

		if( tp->tp_fund & (T_ARRAY | T_RECORD | T_STRINGCONST) )	{
			/* CodePExpr pushed the address of the composite value. */
			if( sz < word_size && word_size % sz == 0 )	{
				C_loi(sz);
				FileAddr(file);
				C_cal("_wdw");
				C_asp(pointer_size);
				C_lfr(pointer_size);
				C_sti(sz);
			}
			else	{
				FileAddr(file);
				C_cal("_wdw");
				C_asp(pointer_size);
				C_lfr(pointer_size);
				C_blm(file->nd_type->next->tp_size);
			}
		}
		else	{
			FileAddr(file);
			C_cal("_wdw");
			C_asp(pointer_size);
			C_lfr(pointer_size);
			C_sti(sz);
		}

		C_cal("_put");
		C_asp(pointer_size);
	}
}

static void CodeWriteln(struct node *file)
{
	if( err_occurred ) return;

	FileAddr(file);
	C_cal("_wln");
	C_asp(pointer_size);
}

static void CodeWriteStrItem(struct node *item)
{
	struct node *expp = item->nd_left;
	struct node *wnode = item->nd_right;
	struct node *pnode = wnode ? wnode->nd_right : NULLNODE;
	struct type *tp = BaseType(expp->nd_type);

	if (err_occurred)
		return;

	if (tp == real_type)
	{
		if (pnode)
			CodePExpr(pnode->nd_left);
		else
			C_loc((arith) -1);
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		CodePExpr(expp);
		C_cal("_pws_real");
		C_asp(real_size + 2 * int_size);
	}
	else if (tp == bool_type)
	{
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		CodePExpr(expp);
		C_cal("_pws_bool");
		C_asp(2 * int_size);
	}
	else if (tp->tp_fund == T_CHAR)
	{
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		CodePExpr(expp);
		C_cal("_pws_char");
		C_asp(2 * int_size);
	}
	else if (tp->tp_fund & (T_INTEGER | T_LONG | T_ENUMERATION))
	{
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		CodePExpr(expp);
		if (tp->tp_fund == T_LONG)
			Long2Int();
		C_cal("_pws_int");
		C_asp(2 * int_size);
	}
	else if (IsTurboString(tp))
	{
		arith stmp = NewPtr(0);
		CodePExpr(expp);
		CodeAddrToTmp(stmp);
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		CodeAddrFromTmp(stmp);
		C_loi((arith) 1);
		CodeAddrFromTmp(stmp);
		C_adp((arith) 1);
		C_cal("_pws_str");
		C_asp(pointer_size + 2 * int_size);
		FreePtr(stmp);
	}
	else if (IsCharArray(tp) && !IsPacked(tp))
	{
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		C_loc(IsCharArray(tp));
		CodePExpr(expp);
		C_cal("_pws_ca");
		C_asp(pointer_size + 2 * int_size);
	}
	else if (tp->tp_fund == T_STRINGCONST || IsString(tp) || IsCharArray(tp))
	{
		arith slen = IsString(tp);
		if (!slen && IsCharArray(tp))
			slen = IsCharArray(tp);
		if (wnode)
			CodePExpr(wnode->nd_left);
		else
			C_loc((arith) 0);
		C_loc(slen);
		CodePExpr(expp);
		C_cal("_pws_str");
		C_asp(pointer_size + 2 * int_size);
	}
}

void ChkWriteStr(struct node *arg)
{
	struct node *dst, *cur;
	char *name = "writestr";

	if (!arg || !arg->nd_right)
	{
		error("\"%s\": string variable and expression expected", name);
		return;
	}
	if (arg->nd_left->nd_right)
	{
		node_error(arg->nd_left->nd_left, "\"%s\": target string can't have a width", name);
		return;
	}
	dst = arg->nd_left->nd_left;
	if (!IsTurboString(BaseType(dst->nd_type)))
	{
		node_error(dst, "\"%s\": string variable expected", name);
		return;
	}
	if (dst->nd_class != Def && dst->nd_class != LinkDef
	    && dst->nd_class != Arrsel && dst->nd_class != Arrow)
	{
		node_error(dst, "\"%s\": string variable expected", name);
		return;
	}
	if (ChkAllowedVar(dst, 0))
	{
		node_error(dst, "\"%s\": illegal string target", name);
		return;
	}
	for (cur = arg->nd_right; cur; cur = cur->nd_right)
	{
		if (!ChkWriteParameter(text_type, cur->nd_left, name))
			return;
	}
	if (err_occurred)
		return;
	C_loc(TurboStringCap(BaseType(dst->nd_type)));
	CodeDAddress(dst);
	C_cal("_pws_begin");
	C_asp(pointer_size + int_size);
	for (cur = arg->nd_right; cur; cur = cur->nd_right)
		CodeWriteStrItem(cur->nd_left);
	C_cal("_pws_end");
}

void ChkStrProc(struct node *arg)
{
	struct node *valitem, *dst;
	struct type *vtp;
	char *name = "str";

	if (!arg || !arg->nd_right || arg->nd_right->nd_right)
	{
		error("\"%s\": value and string variable expected", name);
		return;
	}
	valitem = arg->nd_left;
	if (arg->nd_right->nd_left->nd_right)
	{
		node_error(arg->nd_right->nd_left->nd_left, "\"%s\": target string can't have a width", name);
		return;
	}
	dst = arg->nd_right->nd_left->nd_left;
	vtp = BaseType(valitem->nd_left->nd_type);
	if (!(vtp->tp_fund & T_NUMERIC))
	{
		node_error(valitem->nd_left, "\"%s\": numeric value expected", name);
		return;
	}
	if (!ChkWriteParameter(text_type, valitem, name))
		return;
	if (!IsTurboString(BaseType(dst->nd_type)))
	{
		node_error(dst, "\"%s\": string variable expected", name);
		return;
	}
	if (dst->nd_class != Def && dst->nd_class != LinkDef
	    && dst->nd_class != Arrsel && dst->nd_class != Arrow)
	{
		node_error(dst, "\"%s\": string variable expected", name);
		return;
	}
	if (ChkAllowedVar(dst, 0))
	{
		node_error(dst, "\"%s\": illegal string target", name);
		return;
	}
	if (err_occurred)
		return;
	C_loc(TurboStringCap(BaseType(dst->nd_type)));
	CodeDAddress(dst);
	C_cal("_pws_begin");
	C_asp(pointer_size + int_size);
	CodeWriteStrItem(valitem);
	C_cal("_pws_end");
}

void ChkReadStr(struct node *arg)
{
	struct node *src, *cur;
	struct type *stp;
	char *name = "readstr";

	if (!arg || !arg->nd_right)
	{
		error("\"%s\": source string and variable expected", name);
		return;
	}
	src = arg->nd_left;
	if (!ChkExpression(src))
		return;
	MarkUsed(src);
	stp = BaseType(src->nd_type);
	if (!IsTurboString(stp) && stp->tp_fund != T_STRINGCONST && !IsString(stp))
	{
		node_error(src, "\"%s\": string expression expected", name);
		return;
	}
	for (cur = arg->nd_right; cur; cur = cur->nd_right)
	{
		struct node *v = cur->nd_left;
		struct type *vtp;
		if (!ChkVariable(v))
			return;
		if (ChkAllowedVar(v, 1))
		{
			node_error(v, "\"%s\": illegal variable parameter", name);
			return;
		}
		vtp = BaseType(v->nd_type);
		if (!(vtp->tp_fund & (T_CHAR | T_NUMERIC)) && !IsTurboString(vtp) && vtp != bool_type)
		{
			node_error(v, "\"%s\": illegal parameter type", name);
			return;
		}
	}
	if (err_occurred)
		return;
	if (IsTurboString(stp))
	{
		arith stmp = NewPtr(0);
		CodePExpr(src);
		CodeAddrToTmp(stmp);
		CodeAddrFromTmp(stmp);
		C_loi((arith) 1);
		CodeAddrFromTmp(stmp);
		C_adp((arith) 1);
		C_cal("_prs_begin");
		C_asp(pointer_size + int_size);
		FreePtr(stmp);
	}
	else
	{
		C_loc(IsString(stp));
		CodePExpr(src);
		C_cal("_prs_begin");
		C_asp(pointer_size + int_size);
	}
	for (cur = arg->nd_right; cur; cur = cur->nd_right)
	{
		struct node *v = cur->nd_left;
		struct type *vtp = BaseType(v->nd_type);
		if (IsTurboString(vtp))
		{
			C_loc(TurboStringCap(vtp));
			CodeDAddress(v);
			C_cal("_prs_str");
			C_asp(pointer_size + int_size);
		}
		else if (vtp->tp_fund == T_CHAR)
		{
			C_cal("_prs_char");
			C_lfr(word_size);
			CodeDStore(v);
		}
		else if (vtp == bool_type)
		{
			C_cal("_prs_bool");
			C_lfr(int_size);
			CodeDStore(v);
		}
		else if (vtp->tp_fund == T_REAL)
		{
			C_cal("_prs_real");
			C_lfr(real_size);
			CodeDStore(v);
		}
		else
		{
			C_cal("_prs_int");
			C_lfr(int_size);
			if (vtp->tp_fund == T_LONG)
				Int2Long();
			CodeDStore(v);
		}
	}
}
