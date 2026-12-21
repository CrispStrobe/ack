/* C O D E   G E N E R A T I O N   R O U T I N E S */

#include    <stdio.h>
#include    <stdlib.h>
#include    <string.h>
#include    "parameters.h"
#include	"debug.h"
#include	<assert.h>
#include	<em.h>
#include	<em_mes.h>
#include	<em_reg.h>
#include	<em_abs.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"const.h"
#include	"def.h"
#include	"desig.h"
#include	"enter.h"
#include	"f_info.h"
#include	"idf.h"
#include	"main.h"
#include	"misc.h"
#include	"node.h"
#include	"required.h"
#include	"scope.h"
#include	"type.h"
#include    "code.h"
#include    "progs.h"
#include    "body.h"
#include    "chk_expr.h"
#include    "tmpvar.h"
#include    "typequiv.h"
#include    "error.h"
#include    "lookup.h"
#include    "oop.h"

int fp_used;

static void CodeUoper(struct node *);
static void CodeBoper(struct node *, /* the expression tree itself	*/
label);
static void CodeSet(struct node *);
static void CodeEl(struct node *, struct type *);
static void CodePString(struct node *, struct type *);
/* General internal system API calls */
static void CodeStd(struct node *);

static void genrck(struct type *);
static void RegisterMessages(struct def *);
static void CodeConfDescr(struct type *, struct type *);
static void truthvalue(int relop);

/* Can the element of "i in s" lie outside the bits of the set type? */
static int InNeedsGuard(struct node *elem, struct type *settp)
{
	struct type *tp = elem->nd_type;
	arith lo, hi, maxbit = settp->tp_size * 8 - 1;

	if (int_size != word_size || BaseType(tp)->tp_size > word_size)
		return 0;
	if (elem->nd_class == Value)
		return elem->nd_INT < 0 || elem->nd_INT > maxbit;
	if (!bounded(tp))
		return 1;
	getbounds(tp, &lo, &hi);
	return lo < 0 || hi > maxbit;
}

/* Turbo Pascal strings: save and restore the address of an operand in a
 * compiler-managed temporary (a local pointer slot).
 */
void CodeAddrToTmp(arith tmp)
{
	if (pointer_size == word_size)
		C_stl(tmp);
	else
		C_sdl(tmp);
}

void CodeAddrFromTmp(arith tmp)
{
	if (pointer_size == word_size)
		C_lol(tmp);
	else
		C_ldl(tmp);
}

/* Push the address of a one-byte data block holding the character value of
 * "nd", so that a single character can take part in a string operation.
 * A character constant lives in read-only data; any other character is
 * evaluated and stored in a writable block of its own.
 */
static void CodeCharAsString(struct node *nd)
{
	label blk = ++data_label;

	C_df_dlb(blk);
	if (nd->nd_class == Value && nd->nd_symb == STRING)
	{
		char buf[2];

		buf[0] = (char) nd->nd_INT;
		buf[1] = '\0';
		C_rom_scon(buf, (arith) 2);
		C_lae_dlb(blk, (arith) 0);
	}
	else
	{
		C_bss_cst(word_size, (arith) 0, 1);
		CodePExpr(nd);
		C_lae_dlb(blk, (arith) 0);
		C_sti((arith) 1);
		C_lae_dlb(blk, (arith) 0);
	}
}

/* Evaluate a string operand and remember its address in the temporary
 * "tmp".  A single character is not an address, so it is left to
 * PushStringArg().
 */
static arith StrResultBlock(void);

static void SaveStringOperand(struct node *nd, arith tmp)
{
	struct type *tp = BaseType(nd->nd_type);

	/* A single character is not an address and a character string lives
	 * in read-only data at a fixed address, so only a string variable
	 * needs a temporary. */
	if (tp->tp_fund == T_CHAR || nd->nd_type->tp_fund == T_STRINGCONST)
		return;
	if (IsCharArray(tp) && !IsPacked(tp))
	{
		/* Convert unpacked array[lo..hi] of char into a temporary ShortString */
		arith blk = StrResultBlock();
		C_loc(IsCharArray(tp));
		CodePExpr(nd);
		C_loc((arith) 255);
		C_lae_dlb(blk, (arith) 0);
		C_cal("_asntca");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lae_dlb(blk, (arith) 0);
		CodeAddrToTmp(tmp);
		return;
	}
	CodePExpr(nd);
	CodeAddrToTmp(tmp);
}

/* Push the length and then the address of the string operand "nd", which
 * SaveStringOperand() has evaluated: a character string has a compile-time
 * length, a string variable keeps its length in element 0, and a single
 * character is a string of length one.
 */
static void PushStringArg(struct node *nd, arith tmp)
{
	struct type *tp = BaseType(nd->nd_type);

	if (tp->tp_fund == T_CHAR)
	{
		C_loc((arith) 1);
		CodeCharAsString(nd);
		return;
	}
	if (nd->nd_type->tp_fund == T_STRINGCONST)
	{
		/* the characters of a character string are in read-only data */
		C_loc(nd->nd_type->tp_psize);
		C_lae_dlb(nd->nd_SLA, (arith) 0);
		return;
	}
	if (IsCharArray(tp) && IsPacked(tp))
	{
		C_loc(IsCharArray(tp));
		CodeAddrFromTmp(tmp);
		return;
	}
	/* Element 0 holds the length, the characters start after it. */
	CodeAddrFromTmp(tmp);
	C_loi((arith) 1);
	CodeAddrFromTmp(tmp);
	C_adp((arith) 1);
}

/* A data block for the result of a builtin that yields a string; the value
 * of the expression is its address.
 */
static arith StrResultBlock(void)
{
	arith blk = ++data_label;

	C_df_dlb(blk);
	C_bss_cst((arith) 256, (arith) 0, 1);
	return blk;
}

/* The base address of a string operand (element 0, the length byte), which
 * is what the builtins that change the string in place expect.
 */
#define PushStringBase(nd)	CodePExpr(nd)

/* Turbo Pascal string comparison: _tcmp(a, alen, b, blen) compares two
 * strings and pushes -1, 0 or 1.  The operands are pushed in reverse order,
 * as the ACK libraries expect.
 */
static void CodeStrCompare(struct node *expr, label true_label)
{
	struct node *leftop = expr->nd_left;
	struct node *rightop = expr->nd_right;
	arith ltmp = NewPtr(0);
	arith rtmp = NewPtr(0);

	SaveStringOperand(leftop, ltmp);
	SaveStringOperand(rightop, rtmp);

	PushStringArg(rightop, rtmp);
	PushStringArg(leftop, ltmp);
	C_cal("_tcmp");
	C_asp(2 * pointer_size + 2 * int_size);
	C_lfr(word_size);

	FreePtr(rtmp);
	FreePtr(ltmp);

	truthvalue(expr->nd_symb);
	if (true_label != NO_LABEL)
		C_zeq(true_label);
}

/* Turbo Pascal string concatenation: the result is a string[255] in a
 * data block of its own, so that nested concatenations do not overwrite
 * each other's intermediate result.  _tcc(dst, a, alen, b, blen) truncates.
 */
static void CodeStrConcat(struct node *expr)
{
	struct node *leftop = expr->nd_left;
	struct node *rightop = expr->nd_right;
	label result;
	arith ltmp = NewPtr(0);
	arith rtmp = NewPtr(0);

	result = ++data_label;
	C_df_dlb(result);
	C_bss_cst((arith) 256, (arith) 0, 1);

	SaveStringOperand(leftop, ltmp);
	SaveStringOperand(rightop, rtmp);

	PushStringArg(rightop, rtmp);
	PushStringArg(leftop, ltmp);
	C_lae_dlb(result, (arith) 0);
	C_cal("_tcc");
	C_asp(3 * pointer_size + 2 * int_size);

	FreePtr(rtmp);
	FreePtr(ltmp);

	/* The value of the expression is the address of the result. */
	C_lae_dlb(result, (arith) 0);
}

/* A string passed to a string value parameter of capacity cap: the callee
 * receives a copy of the array, with the length of the actual parameter
 * truncated at that capacity (which may differ from the actual's), so build
 * the copy in a data block of the parameter size and push it.
 */
static void CodeStrParamValue(struct node *nd, struct type *tp)
{
	label blk = ++data_label;
	arith tmp = NewPtr(0);

	C_df_dlb(blk);
	C_bss_cst(tp->tp_size > 0 ? tp->tp_size : word_size, (arith) 0, 1);

	SaveStringOperand(nd, tmp);
	PushStringArg(nd, tmp);			/* srclen, src */
	C_loc(TurboStringCap(tp));		/* cap */
	C_lae_dlb(blk, (arith) 0);		/* dst */
	C_cal("_tasc");
	C_asp(2 * pointer_size + 2 * int_size);

	C_lae_dlb(blk, (arith) 0);
	C_loi(tp->tp_size);
	FreePtr(tmp);
}

/* Turbo Pascal string assignment: _tasc(dst, cap, src, srclen) copies at most
 * "cap" characters, sets the length byte of "dst" and leaves the rest of the
 * destination alone.
 */
static void CodeStrCopy(struct node *left, struct node *right, char *name)
{
	struct desig dsl, dsr;
	struct type *rtp = BaseType(right->nd_type);
	arith cap = TurboStringCap(BaseType(left->nd_type));
	arith dtmp = NewPtr(0);
	arith stmp = NewPtr(0);

	if (rtp->tp_fund != T_CHAR && right->nd_type->tp_fund != T_STRINGCONST)
	{
		dsr = InitDesig;
		CodeExpr(right, &dsr, NO_LABEL);
		if (dsr.dsg_kind != DSG_LOADED)
			CodeAddress(&dsr);
		CodeAddrToTmp(stmp);
	}

	dsl = InitDesig;
	CodeDesig(left, &dsl);
	CodeAddress(&dsl);
	CodeAddrToTmp(dtmp);

	PushStringArg(right, stmp);
	C_loc(cap);
	CodeAddrFromTmp(dtmp);
	C_cal(name);
	C_asp(2 * pointer_size + 2 * int_size);

	FreePtr(stmp);
	FreePtr(dtmp);
}

void CodeStrAppend(struct node *left, struct node *right)
{
	CodeStrCopy(left, right, "_tapp");
}

void CodeStrAssign(struct node *left, struct node *right)
{
	CodeStrCopy(left, right, "_tasc");
}

void CodeCharArrAssign(struct node *left, struct node *right)
{
	struct desig dsl;
	struct type *ltp = BaseType(left->nd_type);
	arith dstlen = IsCharArray(ltp);
	arith dtmp = NewPtr(0);
	arith stmp = NewPtr(0);

	SaveStringOperand(right, stmp);

	dsl = InitDesig;
	CodeDesig(left, &dsl);
	CodeAddress(&dsl);
	CodeAddrToTmp(dtmp);

	PushStringArg(right, stmp);
	C_loc(dstlen);
	CodeAddrFromTmp(dtmp);
	C_cal(IsPacked(ltp) ? "_asnpca" : "_asnca");
	C_asp(2 * pointer_size + 2 * int_size);

	FreePtr(stmp);
	FreePtr(dtmp);
}

static void CodeCharArrParamValue(struct node *nd, struct type *tp)
{
	label blk = ++data_label;
	arith tmp = NewPtr(0);

	C_df_dlb(blk);
	C_bss_cst(tp->tp_size > 0 ? tp->tp_size : word_size, (arith) 0, 1);

	SaveStringOperand(nd, tmp);
	PushStringArg(nd, tmp);
	C_loc(IsCharArray(tp));
	C_lae_dlb(blk, (arith) 0);
	C_cal(IsPacked(tp) ? "_asnpca" : "_asnca");
	C_asp(2 * pointer_size + 2 * int_size);

	C_lae_dlb(blk, (arith) 0);
	C_loi(tp->tp_size);
	FreePtr(tmp);
}

static void CodeStrAssignOld(struct node *left, struct node *right)
{
	struct desig dsl, dsr;
	struct type *rtp = BaseType(right->nd_type);
	arith cap = TurboStringCap(BaseType(left->nd_type));
	arith dtmp = NewPtr(0);
	arith stmp = NewPtr(0);

	if (rtp->tp_fund != T_CHAR && right->nd_type->tp_fund != T_STRINGCONST)
	{
		dsr = InitDesig;
		CodeExpr(right, &dsr, NO_LABEL);
		if (dsr.dsg_kind != DSG_LOADED)
			CodeAddress(&dsr);
		CodeAddrToTmp(stmp);
	}

	dsl = InitDesig;
	CodeDesig(left, &dsl);
	CodeAddress(&dsl);
	CodeAddrToTmp(dtmp);

	PushStringArg(right, stmp);
	C_loc(cap);
	CodeAddrFromTmp(dtmp);
	C_cal("_tasc");
	C_asp(2 * pointer_size + 2 * int_size);

	FreePtr(stmp);
	FreePtr(dtmp);
}

extern void call_ini(int nonlocal);
extern arith sfr_base;

/* The routine that ends the program. With -T on the 8051 targets
 * (Turbo51), _exit: their files are written a character at a time
 * (standard output, Assign drivers), so nothing waits to be flushed, and
 * Turbo Pascal adds no newline after an unfinished last line; _hlt would
 * link the close of every file. */
int t51_no_xfl;
int t51_real_files;	/* a reset or rewrite was compiled */

static int T51ConstSet(struct node *el, arith sz);

static char *HaltName(void)
{
	return options['T'] && sfr_base ? "_exit" : "_hlt";
}




/* Label in front of the epilogue of the routine (or main program) whose
 * statement part is being compiled; allocated by the first exit.
 * Statement parts do not nest, so one variable suffices.
 */
static label ExitLabel;

/* Innermost loop, for break and continue (Turbo Pascal).  The labels
 * are allocated by the first break or continue that needs them, so
 * loops without them compile exactly as before.
 */
int LoopDepth;
label BreakLabel, ContinueLabel;

void EnterLoop(struct loopstate *save, label cont)
{
	save->ls_depth = LoopDepth++;
	save->ls_break = BreakLabel;
	save->ls_continue = ContinueLabel;
	BreakLabel = NO_LABEL;
	ContinueLabel = cont;
}

void LeaveLoop(struct loopstate *save)
{
	if (BreakLabel)
		C_df_ilb(BreakLabel);
	LoopDepth = save->ls_depth;
	BreakLabel = save->ls_break;
	ContinueLabel = save->ls_continue;
}

static void CodeFil(void)
{
	if (!options['L'])
		C_fil_dlb((label ) 1, (arith) 0);
}

void CodeStatementLine(char *file, unsigned int line)
{
	struct source_file {
		const char *name;
		label address;
		struct source_file *next;
	};
	static struct source_file *files;
	struct source_file *entry;

	if (options['L'])
		return;
	if (options['j']) {
		for (entry = files; entry; entry = entry->next)
			if (strcmp(entry->name, file) == 0)
				break;
		if (!entry) {
			entry = malloc(sizeof(*entry));
			if (!entry)
				fatal("out of memory for source filenames");
			entry->name = file;
			entry->address = ++data_label;
			entry->next = files;
			files = entry;
			C_df_dlb(entry->address);
			C_rom_scon(file, (arith)(strlen(file) + 1));
		}
		/* Control can enter a statement from a different source file. */
		C_fil_dlb(entry->address, (arith)0);
	}
	C_lin((arith)line);
}

void routine_label(struct def * df)
{
	df->prc_label = ++data_label;
	C_df_dlb(df->prc_label);
	C_rom_scon(df->df_idf->id_text, (arith)(strlen(df->df_idf->id_text) + 1));
}

void RomString(struct node *nd)
{
	arith total, pos;
	char *s = nd->nd_STR;

	C_df_dlb(++data_label);

	/* A string of the string_type is null-terminated. */
	if (nd->nd_type == string_type)
		total = nd->nd_SLE + 1; /* with trailing '\0' */
	else
		/* an empty character string still needs a data block */
		total = nd->nd_SLE > 0 ? nd->nd_SLE : (arith) 1;

	/* Chunk long strings so em_ass never hits its per-scon length cap. */
	for (pos = 0; pos < total; )
	{
		arith chunk = total - pos;
		if (chunk > 64)
			chunk = 64;
		C_rom_scon(s + pos, chunk);
		pos += chunk;
	}

	nd->nd_SLA = data_label;
}

void RomReal(struct node *nd)
{
	if (!nd->nd_RLA)
	{
		C_df_dlb(++data_label);
		nd->nd_RLA = data_label;
		C_rom_fcon(nd->nd_REL, nd->nd_type->tp_size);
	}
}

void BssVarUntil(struct def *stop)
{
	/*	Emit bss for the global variables declared after "stop"; used
		for a variable declaration part that follows the procedures
		(Turbo Pascal allows it), where BssVar() has already run.
	 */
	struct def *df = GlobalScope->sc_def;

	while (df && df != stop)
	{
		if (df->df_kind == D_VARIABLE && df->var_name && !(df->df_flags & D_TCINIT))
		{
			if (df->df_flags & D_EXPORTED)
				C_exa_dnam(df->var_name);
			C_df_dnam(df->var_name);
			C_bss_cst(df->var_byte ? (arith) 1 : df->df_type->tp_size, (arith) 0, 0);
		}
		df = df->df_nextinscope;
	}
}

void BssVar(void)
{
	/* generate bss segments for global variables */
	struct def *df = GlobalScope->sc_def;

	while (df)
	{
		if (df->df_kind == D_VARIABLE && !(df->df_flags & D_TCINIT))
		{
			if (df->df_flags & D_EXPORTED)
				C_exa_dnam(df->var_name);
			C_df_dnam(df->var_name);

			/* ??? undefined value ??? */
			C_bss_cst(df->var_byte ? (arith) 1 : df->df_type->tp_size, (arith) 0, 0);
		}
		df = df->df_nextinscope;
	}
	if (!options['s'])
	{
		/* The implicit standard files live in the main program and are
		 * shared with separately compiled user units, which only refer
		 * to them.
		 */
		if (StdInputDef && StdInputDef->df_scope == PervasiveScope)
		{
			C_exa_dnam(StdInputDef->var_name);
			if (!compiling_unit)
			{
				C_df_dnam(StdInputDef->var_name);
				C_bss_cst(StdInputDef->df_type->tp_size, (arith) 0, 0);
			}
		}
		if (StdOutputDef && StdOutputDef->df_scope == PervasiveScope)
		{
			C_exa_dnam(StdOutputDef->var_name);
			if (!compiling_unit)
			{
				C_df_dnam(StdOutputDef->var_name);
				C_bss_cst(StdOutputDef->df_type->tp_size, (arith) 0, 0);
			}
		}
	}
}

static void emit_tc_zeros(arith n)
{
	static char zbuf[64];
	while (n > 0)
	{
		arith chunk = n > (arith) sizeof(zbuf) ? (arith) sizeof(zbuf) : n;
		C_con_scon(zbuf, chunk);
		n -= chunk;
	}
}

static int chk_tc_elem(struct type *tp, struct node *init)
{
	if (!tp || tp == error_type || !init)
		return 0;
	if (tp->tp_fund == T_ARRAY && !IsTurboString(tp) && !IsDynArray(tp)
	    && init->nd_class == Link)
	{
		arith lo, hi, n, cnt = 0;
		struct node *p;

		getbounds(IndexType(tp), &lo, &hi);
		n = hi - lo + 1;
		for (p = init; p; p = p->nd_right)
		{
			if (!chk_tc_elem(tp->arr_elem, p->nd_left))
				return 0;
			cnt++;
		}
		if (cnt != n)
		{
			node_error(init, "wrong number of elements in typed constant array");
			return 0;
		}
		return 1;
	}
	if (tp->tp_fund == T_RECORD && init->nd_class == Link && init->nd_symb == ':')
	{
		struct node *p;
		for (p = init; p; p = p->nd_right)
		{
			struct def *fdf;
			if (!p->nd_IDF)
				continue;
			fdf = lookup(p->nd_IDF, tp->rec_scope, D_INUSE);
			if (!fdf || fdf->df_kind != D_FIELD)
				return 0;
			if (!chk_tc_elem(fdf->df_type, p->nd_left))
				return 0;
		}
		return 1;
	}
	if (tp->tp_fund == T_SET && (init->nd_class == Set || init->nd_class == Xset))
	{
		struct node *p;
		for (p = init->nd_right; p; p = p->nd_right)
		{
			struct node *el = p->nd_left;
			if (!el)
				continue;
			if (el->nd_class == Link && el->nd_symb == UPTO)
			{
				if (!el->nd_left || el->nd_left->nd_class != Value
				    || !el->nd_right || el->nd_right->nd_class != Value)
				{
					node_error(el, "constant expected in typed constant");
					return 0;
				}
			}
			else if (el->nd_class != Value)
			{
				node_error(el, "constant expected in typed constant");
				return 0;
			}
		}
		return 1;
	}
	if (init->nd_class != Value)
	{
		node_error(init, "constant expected in typed constant");
		return 0;
	}
	if (init->nd_type == error_type)
		return 0;
	if (!TstAssCompat(tp, init->nd_type))
	{
		node_error(init, "type incompatibility in typed constant");
		return 0;
	}
	return 1;
}

static void emit_tc_elem(struct type *tp, struct node *init, arith slot_size)
{
	arith emitted = 0;

	if (tp->tp_fund == T_ARRAY && !IsTurboString(tp) && !IsDynArray(tp)
	    && init->nd_class == Link)
	{
		struct node *p;
		for (p = init; p; p = p->nd_right)
		{
			emit_tc_elem(tp->arr_elem, p->nd_left, tp->arr_elsize);
			emitted += tp->arr_elsize;
		}
	}
	else if (tp->tp_fund == T_RECORD && init->nd_class == Link && init->nd_symb == ':')
	{
		struct rec_init_ent {
			arith off;
			arith fsz;
			struct def *fdf;
			struct node *val;
		};
		struct rec_init_ent stack_ents[32];
		struct rec_init_ent *ents = stack_ents;
		int cap = 32, n = 0, i, j;
		struct node *p;
		arith cur_off = 0;

		for (p = init; p; p = p->nd_right)
		{
			struct def *fdf;
			if (!p->nd_IDF)
				continue;
			fdf = lookup(p->nd_IDF, tp->rec_scope, D_INUSE);
			if (!fdf || fdf->df_kind != D_FIELD)
				continue;
			if (n >= cap)
			{
				int ncap = cap * 2;
				struct rec_init_ent *ne = (struct rec_init_ent *)
					malloc((size_t) ncap * sizeof(*ne));
				memcpy(ne, ents, (size_t) n * sizeof(*ne));
				if (ents != stack_ents)
					free(ents);
				ents = ne;
				cap = ncap;
			}
			ents[n].off = fdf->fld_off;
			ents[n].fsz = (fdf->fld_flags & F_PACKED)
				? fdf->df_type->tp_psize : fdf->df_type->tp_size;
			ents[n].fdf = fdf;
			ents[n].val = p->nd_left;
			n++;
		}
		for (i = 1; i < n; i++)
		{
			struct rec_init_ent key = ents[i];
			j = i - 1;
			while (j >= 0 && ents[j].off > key.off)
			{
				ents[j + 1] = ents[j];
				j--;
			}
			ents[j + 1] = key;
		}
		for (i = 0; i < n; i++)
		{
			if (ents[i].off < cur_off)
				continue;
			if (ents[i].off > cur_off)
			{
				emit_tc_zeros(ents[i].off - cur_off);
				cur_off = ents[i].off;
			}
			emit_tc_elem(ents[i].fdf->df_type, ents[i].val, ents[i].fsz);
			cur_off += ents[i].fsz;
		}
		if (ents != stack_ents)
			free(ents);
		emitted = cur_off;
	}
	else if (IsTurboString(tp))
	{
		char sbuf[264];
		arith cap = TurboStringCap(tp);
		arith slen, total, pos;
		memset(sbuf, 0, sizeof(sbuf));
		if (init->nd_type == char_type)
		{
			sbuf[0] = 1;
			sbuf[1] = (char) init->nd_INT;
		}
		else
		{
			slen = init->nd_SLE;
			if (slen > cap)
				slen = cap;
			sbuf[0] = (char) slen;
			if (slen > 0)
				memcpy(sbuf + 1, init->nd_STR, (size_t) slen);
		}
		total = slot_size <= (arith) sizeof(sbuf) ? slot_size : cap + 1;
		for (pos = 0; pos < total; )
		{
			arith chunk = total - pos;
			if (chunk > 64)
				chunk = 64;
			C_con_scon(sbuf + pos, chunk);
			pos += chunk;
		}
		emitted = total;
	}
	else if (IsString(tp) || IsCharArray(tp))
	{
		arith flen = IsString(tp);
		arith i;
		if (!flen)
			flen = IsCharArray(tp);
		if (IsPacked(tp))
		{
			char c;
			for (i = 0; i < flen; i++)
			{
				if (init->nd_type == char_type)
					c = (i == 0) ? (char) init->nd_INT : ' ';
				else
					c = (i < init->nd_SLE) ? init->nd_STR[i] : ' ';
				C_con_scon(&c, (arith) 1);
			}
			emitted = flen;
		}
		else
		{
			arith esz = tp->arr_elsize;
			for (i = 0; i < flen; i++)
			{
				char nbuf[16];
				unsigned char ch;
				if (init->nd_type == char_type)
					ch = (i == 0) ? (unsigned char) init->nd_INT : (unsigned char) ' ';
				else
					ch = (i < init->nd_SLE) ? (unsigned char) init->nd_STR[i] : (unsigned char) ' ';
				sprintf(nbuf, "%u", (unsigned) ch);
				C_con_icon(nbuf, esz);
			}
			emitted = flen * esz;
		}
	}
	else if (tp->tp_fund & T_ORDINAL)
	{
		char nbuf[32];
		arith esz = (slot_size < tp->tp_size) ? slot_size : tp->tp_size;
		sprintf(nbuf, "%ld", (long) init->nd_INT);
		C_con_icon(nbuf, esz);
		emitted = esz;
	}
	else if (tp == real_type)
	{
		char fbuf[64];
		fp_used = 1;
		if (BaseType(init->nd_type) == int_type)
		{
			sprintf(fbuf, "%ld.0", (long) init->nd_INT);
			C_con_fcon(fbuf, real_size);
		}
		else
			C_con_fcon(init->nd_REL, real_size);
		emitted = real_size;
	}
	else if (tp->tp_fund == T_SET && (init->nd_class == Set || init->nd_class == Xset))
	{
		/* Emit static set bitmask as word_size-byte unsigned words
		 * so EM SET/INN layout matches on little-endian, big-endian,
		 * and 16-bit targets alike.
		 */
		arith nw = tp->tp_size / word_size;
		arith w;

		if (init->nd_class == Set)
		{
			arith *st = init->nd_set;
			arith nw_src = (st && init->nd_type && init->nd_type != emptyset_type)
				? (init->nd_type->tp_size / word_size) : 0;
			for (w = 0; w < nw; w++)
			{
				char nbuf[32];
				unsigned long val = (st && w < nw_src) ? (unsigned long) st[w] : 0UL;
				sprintf(nbuf, "%lu", val);
				C_con_ucon(nbuf, word_size);
			}
			emitted = nw * word_size;
		}
		else
		{
			arith bpw = word_size * 8;
			unsigned long words[64];
			struct node *p;

			if (nw > 64)
				nw = 64;
			memset(words, 0, sizeof(words));
			for (p = init->nd_right; p; p = p->nd_right)
			{
				struct node *el = p->nd_left;
				arith lo, hi, k;
				if (!el)
					continue;
				if (el->nd_class == Link && el->nd_symb == UPTO)
				{
					lo = el->nd_left->nd_INT;
					hi = el->nd_right->nd_INT;
				}
				else
					lo = hi = el->nd_INT;
				for (k = lo; k <= hi; k++)
				{
					if (k >= 0 && k < nw * bpw)
						words[k / bpw] |= (1UL << (k % bpw));
				}
			}
			for (w = 0; w < nw; w++)
			{
				char nbuf[32];
				sprintf(nbuf, "%lu", words[w]);
				C_con_ucon(nbuf, word_size);
			}
			emitted = nw * word_size;
		}
	}
	else if (tp->tp_fund == T_POINTER)
	{
		C_con_ucon("0", pointer_size);
		emitted = pointer_size;
	}
	else if (tp->tp_fund & T_ROUTINE)
	{
		C_con_ucon("0", pointer_size);
		C_con_ucon("0", pointer_size);
		emitted = 2 * pointer_size;
	}
	if (slot_size > emitted)
		emit_tc_zeros(slot_size - emitted);
}

void CodeTypedConstData(struct def *df, struct node *init)
{
	if (!chk_tc_elem(df->df_type, init))
		return;
	if (err_occurred)
		return;
	C_df_dnam(df->var_name);
	emit_tc_elem(df->df_type, init, df->df_type->tp_size);
}

static void CodeDynArrLitToTmp(arith ltmp, struct type *ltp, struct node *right)
{
	struct type *etp = ltp->arr_elem;
	arith elsz = ltp->arr_elsize;
	arith n = 0, i = 0;
	struct node *p;
	arith dtmp = NewPtr(0);

	for (p = right->nd_right; p; p = p->nd_right)
		n++;

	C_loc(elsz);
	C_loc(n);
	CodeAddrFromTmp(ltmp);
	C_cal("_daset");
	C_asp(pointer_size + 2 * int_size);

	if (n > 0)
	{
		CodeAddrFromTmp(ltmp);
		C_loi(pointer_size);
		CodeAddrToTmp(dtmp);

		for (p = right->nd_right; p; p = p->nd_right, i++)
		{
			struct node *el = p->nd_left;
			arith off = i * elsz;

			if (IsTurboString(etp))
			{
				arith stmp = NewPtr(0);
				SaveStringOperand(el, stmp);
				PushStringArg(el, stmp);
				C_loc(TurboStringCap(etp));
				CodeAddrFromTmp(dtmp);
				if (off)
					C_adp(off);
				C_cal("_tasc");
				C_asp(2 * pointer_size + 2 * int_size);
				FreePtr(stmp);
			}
			else if ((etp->tp_fund & (T_ARRAY | T_RECORD)) && !IsDynArray(etp))
			{
				if (el->nd_class == Link)
				{
					/* Record or fixed-array typed-constant element inside a
					 * dynamic array initializer: emit static data block and copy.
					 */
					if (chk_tc_elem(etp, el) && !err_occurred && etp->tp_size > 0)
					{
						label dlb = ++data_label;
						C_df_dlb(dlb);
						emit_tc_elem(etp, el, etp->tp_size);
						if (etp->tp_size % word_size == 0)
						{
							C_lae_dlb(dlb, (arith) 0);
							CodeAddrFromTmp(dtmp);
							if (off)
								C_adp(off);
							C_blm(etp->tp_size);
						}
						else
						{
							C_loc(etp->tp_size);
							CodeAddrFromTmp(dtmp);
							if (off)
								C_adp(off);
							C_lae_dlb(dlb, (arith) 0);
							C_cal("_pmove");
							C_asp(2 * pointer_size + int_size);
						}
					}
				}
				else if (etp->tp_size > 0 && etp->tp_size % word_size == 0)
				{
					CodePExpr(el);
					CodeAddrFromTmp(dtmp);
					if (off)
						C_adp(off);
					C_blm(etp->tp_size);
				}
				else if (etp->tp_size > 0)
				{
					arith stmp = NewPtr(0);
					CodePExpr(el);
					CodeAddrToTmp(stmp);
					C_loc(etp->tp_size);
					CodeAddrFromTmp(dtmp);
					if (off)
						C_adp(off);
					CodeAddrFromTmp(stmp);
					C_cal("_pmove");
					C_asp(2 * pointer_size + int_size);
					FreePtr(stmp);
				}
			}
			else if (IsDynArray(etp) && el->nd_class == Xset)
			{
				arith subtmp = NewPtr(0);
				CodeAddrFromTmp(dtmp);
				if (off)
					C_adp(off);
				CodeAddrToTmp(subtmp);
				CodeDynArrLitToTmp(subtmp, etp, el);
				FreePtr(subtmp);
			}
			else if (etp->tp_fund == T_SET && (el->nd_class == Set || el->nd_class == Xset))
			{
				struct type *savetp = el->nd_type;
				if (savetp == emptyset_type)
					el->nd_type = etp;
				CodePExpr(el);
				el->nd_type = savetp;
				CodeAddrFromTmp(dtmp);
				if (off)
					C_adp(off);
				C_sti(etp->tp_size);
			}
			else
			{
				if ((etp->tp_fund & T_ROUTINE) && el->nd_type == nil_type)
					C_zer(2 * pointer_size);
				else
				{
					CodePExpr(el);
					if (etp == real_type && BaseType(el->nd_type) == int_type)
					{
						fp_used = 1;
						Int2Real(el->nd_type->tp_size);
					}
					RangeCheck(etp, el->nd_type);
				}
				CodeAddrFromTmp(dtmp);
				if (off)
					C_adp(off);
				C_sti(etp->tp_size);
			}
		}
	}

	FreePtr(dtmp);
}

void CodeDynArrLit(struct node *left, struct node *right)
{
	arith ltmp = NewPtr(0);

	CodeDAddress(left);
	CodeAddrToTmp(ltmp);
	CodeDynArrLitToTmp(ltmp, left->nd_type, right);
	FreePtr(ltmp);
}

void CodeStrSliceAssign(struct node *dst, struct node *lo, struct node *hi, struct node *rhs)
{
	arith rtmp = NewPtr(0);

	SaveStringOperand(rhs, rtmp);
	PushStringArg(rhs, rtmp);
	CodePExpr(hi);
	CodePExpr(lo);
	C_loc(TurboStringCap(BaseType(dst->nd_type)));
	CodeDAddress(dst);
	C_cal("_tstr_setslice");
	C_asp(2 * pointer_size + 4 * int_size);
	FreePtr(rtmp);
}

static arith CodeGtoDescr(struct scope *sc)
{
	/*	Create code for goto descriptors
	 */

	struct node *lb = sc->sc_lablist;
	int first = 1;

	while (lb)
	{
		if (lb->nd_def->lab_descr)
		{
			if (first)
			{
				/* create local for target SP */
				sc->sc_off = -WA(pointer_size - sc->sc_off);
				C_ms_gto();
				first = 0;
			}
			C_df_dlb(lb->nd_def->lab_descr);
			C_rom_ilb(lb->nd_def->lab_no);
			C_rom_cst(sc->sc_off);
		}
		lb = lb->nd_next;
	}
	if (!first)
		return sc->sc_off;
	else
		return (arith) 0;
}

static void CodeInitVars(struct scope *sc)
{
	struct def *d;

	for (d = sc->sc_def; d; d = d->df_nextinscope)
	{
		struct node *init;
		struct type *tp;

		if (d->df_kind != D_VARIABLE)
			continue;
		tp = d->df_type;
		if (tp == error_type)
			continue;
		/* Local dynamic arrays must start as NULL (length 0) so
		 * SetLength/Length/High never read uninitialized stack data.
		 */
		if (IsDynArray(tp) && !d->var_name && !(d->df_flags & (D_VALPAR | D_VARPAR)))
		{
			C_zer(pointer_size);
			C_lal(d->var_off);
			C_sti(pointer_size);
			if (!d->var_init)
				continue;
		}
		if (!d->var_init || (d->df_flags & (D_VALPAR | D_VARPAR)))
			continue;
		init = d->var_init;
		if (init->nd_type == error_type)
			continue;
		if (IsDynArray(tp) && init->nd_class == Xset)
		{
			/* Typed constant or initialized var dynamic array: array of T = (...) */
			arith ltmp = NewPtr(0);
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			CodeAddrToTmp(ltmp);
			CodeDynArrLitToTmp(ltmp, tp, init);
			FreePtr(ltmp);
			continue;
		}
		if (tp->tp_fund == T_SET && (init->nd_class == Set || init->nd_class == Xset))
		{
			struct type *savetp = init->nd_type;
			if (savetp == emptyset_type)
				init->nd_type = tp;
			CodePExpr(init);
			init->nd_type = savetp;
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_sti(tp->tp_size);
			continue;
		}
		if (IsCharArray(tp))
		{
			arith stmp = NewPtr(0);
			SaveStringOperand(init, stmp);
			PushStringArg(init, stmp);
			C_loc(IsCharArray(tp));
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_cal(IsPacked(tp) ? "_asnpca" : "_asnca");
			C_asp(2 * pointer_size + 2 * int_size);
			FreePtr(stmp);
			continue;
		}
		if (init->nd_class == Name && init->nd_IDF && !d->var_name)
		{
			/* Local initialized array/record: copy from static template */
			if (tp->tp_size > 0 && tp->tp_size % word_size == 0)
			{
				C_lae_dnam(init->nd_IDF->id_text, (arith) 0);
				C_lal(d->var_off);
				C_blm(tp->tp_size);
			}
			else if (tp->tp_size > 0)
			{
				C_loc(tp->tp_size);
				C_lal(d->var_off);
				C_lae_dnam(init->nd_IDF->id_text, (arith) 0);
				C_cal("_pmove");
				C_asp(2 * pointer_size + int_size);
			}
			continue;
		}
		if (tp->tp_fund & T_ORDINAL)
		{
			if (BaseType(tp) == long_type && long_type->tp_size > word_size)
				C_ldc(init->nd_INT);
			else
			{
				C_loc(init->nd_INT);
				if (BaseType(tp) == long_type)
					Int2Long();
			}
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_sti(d->var_byte ? (arith) 1 : tp->tp_size);	/* lookup.c */
		}
		else if (tp == real_type)
		{
			fp_used = 1;
			if (BaseType(init->nd_type) == int_type)
			{
				C_loc(init->nd_INT);
				Int2Real(int_size);
			}
			else
			{
				RomReal(init);
				C_lae_dlb(init->nd_RLA, (arith) 0);
				C_loi(real_size);
			}
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_sti(real_size);
		}
		else if (tp->tp_fund == T_POINTER || IsDynArray(tp))
		{
			C_zer(pointer_size);
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_sti(pointer_size);
		}
		else if (tp->tp_fund & T_ROUTINE)
		{
			C_zer(2 * pointer_size);
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_sti(2 * pointer_size);
		}
		else if (IsTurboString(tp))
		{
			if (init->nd_type == char_type)
			{
				C_loc((arith) 1);
				CodeCharAsString(init);
			}
			else
			{
				C_loc(init->nd_SLE);
				C_lae_dlb(init->nd_SLA, (arith) 0);
			}
			C_loc(TurboStringCap(tp));
			if (d->var_name)
				C_lae_dnam(d->var_name, (arith) 0);
			else
				C_lal(d->var_off);
			C_cal("_tasc");
			C_asp(2 * pointer_size + 2 * int_size);
		}
	}
}

int compiling_unit = 0;	/* the source file is a "unit", not a program */
int unit_private = 0;	/* in its implementation: a new procedure is the
			 * unit's own, as in Turbo Pascal (no other file
			 * can name it) */

#define MAX_IMPORTED_UNITS 64
static char *imported_units[MAX_IMPORTED_UNITS];
int n_imported_units = 0;	/* (also lookup.c) */

static char *own_unit_name;

void SetOwnUnitName(const char *name)
{
	own_unit_name = strdup(name);
}

/* Can "name" qualify an identifier as in Name.X?  The built-in unit
 * shims, user units imported with "uses", and the unit being compiled.
 */
int IsUnitQualifier(const char *name)
{
	static const char *const builtin[] = {
		"system", "sysutils", "math", "strutils", "dateutils",
		"crt", "dos", "types", "classes", 0
	};
	int i;

	for (i = 0; builtin[i]; i++)
		if (strcmp(name, builtin[i]) == 0)
			return 1;
	for (i = 0; i < n_imported_units; i++)
		if (strcmp(name, imported_units[i]) == 0)
			return 1;
	return own_unit_name && strcmp(name, own_unit_name) == 0;
}

void RegisterImportedUnit(const char *name)
{
	int i;
	for (i = 0; i < n_imported_units; i++)
		if (strcmp(imported_units[i], name) == 0)
			return;
	if (n_imported_units < MAX_IMPORTED_UNITS)
		imported_units[n_imported_units++] = strdup(name);
}

/* Unit initialization (_uinit_NAME) and finalization (_ufini_NAME)
 * routines.  The main program calls every imported unit's init after
 * opening the standard files, and the finis in reverse order at its end.
 */
void CodeBeginUnitProc(struct def *df, const char *prefix, const char *unitname)
{
	char sym[128];

	snprintf(sym, sizeof(sym), "%s%s", prefix, unitname);
	TmpOpen(df->prc_vis->sc_scope);
	ExitLabel = NO_LABEL;
	LoopDepth = 0;
	BreakLabel = ContinueLabel = NO_LABEL;
	C_exp(sym);
	C_pro_narg(sym);
	C_ms_par((arith) 0);
	CodeFil();
	CodeInitVars(df->prc_vis->sc_scope);
}

void CodeEndUnitInit(struct def *df)
{
	if (ExitLabel != NO_LABEL)
		C_df_ilb(ExitLabel);
	C_ret((arith) 0);
	C_end(-df->prc_vis->sc_scope->sc_off);
	TmpClose();
}

arith CodeBeginBlock(struct def *df)
{
	/*	Generate code at the beginning of the main program,
	 procedure or function.
	 */

	arith StackAdjustment = 0;
	arith offset = 0; /* offset to save StackPointer */

	TmpOpen(df->prc_vis->sc_scope);
	ExitLabel = NO_LABEL;
	LoopDepth = 0;
	BreakLabel = ContinueLabel = NO_LABEL;

	if (df->df_kind == D_MODULE) /* nothing */
		;
	else if (df->df_kind == D_PROGRAM)
	{
		C_exp("_m_a_i_n");
		C_pro_narg("_m_a_i_n");
		C_ms_par((arith) 0);
		offset = CodeGtoDescr(df->prc_vis->sc_scope);
		CodeFil();

		/* initialize external files */
		call_ini(offset != 0);
		/* ignore floating point underflow (the 8051 targets' float
		 * routines raise no EFUNFL: with -T there is no trap code to
		 * tell, and none is linked for it) */
		if (!(options['T'] && sfr_base))
		{
			C_lim();
			C_loc((arith)(1 << EFUNFL));
			C_ior(int_size);
			C_sim();
		}
		std_files_branch();
		/* call initialization blocks of imported user units (after
		 * INPUT/OUTPUT are set up: the units share them) */
		{
			int ui;
			for (ui = 0; ui < n_imported_units; ui++)
			{
				char sym[128];
				snprintf(sym, sizeof(sym), "_uinit_%s", imported_units[ui]);
				C_cal(sym);
			}
		}
	}
	else if (df->df_kind & (D_PROCEDURE | D_FUNCTION))
	{
		struct type *tp;
		struct paramlist *param;

		C_pro_narg(df->prc_name);
		C_ms_par(df->df_type->prc_nbpar);

		offset = CodeGtoDescr(df->prc_vis->sc_scope);
		CodeFil();

		if (options['t'])
		{
			C_lae_dlb(df->prc_label, (arith) 0);
			C_cal("procentry");
			C_asp(pointer_size);
		}

		/* prc_bool is the local variable that indicates if the
		 * function result is assigned. This and can be disabled
		 * with the -R option. The variable, however, is always
		 * allocated and initialized.
		 */
		if (df->prc_res)
		{
			C_zer((arith) int_size);
			C_stl(df->prc_bool);
		}
		for (param = ParamList(df->df_type) ; param; param = param->next)
		{
			if (!IsVarParam(param))
			{
				tp = TypeOfParam(param);

				if (IsConformantArray(tp))
				{
					/* Here, we have to make a copy of the
					 array. We must also remember how much
					 room is reserved for copies, because
					 we have to adjust the stack pointer
					 before we return.
					 */

					if (!StackAdjustment)
					{
						/* First time we get here
						 */
						StackAdjustment = NewInt(0);
						C_loc((arith) 0);
						C_stl(StackAdjustment);
					}
					/* Address of array */
					if (pointer_size == word_size)
						C_lol(param->par_def->var_off);
					else
						C_ldl(param->par_def->var_off);

					/* First compute size of the array */
					C_lol(tp->arr_cfdescr + word_size);
					C_inc();
					/* gives number of elements */
					C_lol(tp->arr_cfdescr + 2 * word_size);
					/* size of elements */
					C_mli(word_size);
					C_loc(word_size - 1);
					C_adi(word_size);
					C_loc(word_size - 1);
					C_com(word_size);
					C_and(word_size);
					C_dup(word_size);
					C_lol(StackAdjustment);
					C_adi(word_size);
					C_stl(StackAdjustment);
					/* remember stack adjustments */

					C_los(word_size); /* copy */
					C_lor((arith) 1);
					/* push new address of array
					 ... downwards ... ???
					 */
					if (pointer_size == word_size)
						C_stl(param->par_def->var_off);
					else
						C_sdl(param->par_def->var_off);
				}
			}
		}
	}
	else
	{
		crash("(CodeBeginBlock)");
		UNREACHABLE_CODE;
	}

	if (offset)
	{
		/* save SP for non-local jump */
		C_lor((arith) 1);
		if (pointer_size == word_size)
			C_stl(offset);
		else
			C_sdl(offset);
	}
	if (df->df_kind != D_MODULE)
		CodeInitVars(df->prc_vis->sc_scope);
	return StackAdjustment;
}

void CodeEndBlock(struct def *df, arith StackAdjustment)
{
	if (ExitLabel)
	{
		/* target of exit: the routine's normal epilogue */
		C_df_ilb(ExitLabel);
		ExitLabel = NO_LABEL;
	}
	if (df->df_kind == D_PROGRAM)
	{
		int ui;
		for (ui = n_imported_units - 1; ui >= 0; ui--)
		{
			char sym[128];
			snprintf(sym, sizeof(sym), "_ufini_%s", imported_units[ui]);
			C_cal(sym);
		}
		/* a unit may read or write INPUT/OUTPUT where the program
		 * itself does not */
		if (n_imported_units)
			use_std_files();
		std_files_setup();
		if (options['T'] && sfr_base)
		{
			/* The i51 startup reports status zero when main returns. */
			C_ret((arith) 0);
			t51_no_xfl = 1;
		}
		else
		{
			C_loc((arith) 0);
			C_cal(HaltName());
		}
	}
	else if (df->df_kind & (D_PROCEDURE | D_FUNCTION))
	{
		struct type *tp;

		if (StackAdjustment)
		{
			/* remove copies of conformant arrays */
			C_lol(StackAdjustment);
			C_ass(word_size);
			FreeInt(StackAdjustment);
		}
		if (!options['n'])
			RegisterMessages(df->prc_vis->sc_scope->sc_def);

		if (options['t'])
		{
			C_lae_dlb(df->prc_label, (arith) 0);
			C_cal("procexit");
			C_asp(pointer_size);
		}
		if ( (tp = ResultType(df->df_type)) && df->prc_asm )
		{
			/* Turbo51 Assembler function: its code left the result
			 * at Result (.fra), where the caller's lfr finds it; a
			 * Byte or Char result in A, as Turbo51 returns it */
			if (sfr_base && tp->tp_size == word_size
			    && (tp == char_type || (tp->tp_fund == T_SUBRANGE
				&& tp->sub_lb >= 0 && tp->sub_ub <= 255)))
			{
				static char t[] = "\tmov .fra,a\n\tmov .fra+1,#0\n";

				C_mes_begin(ms_asm);
				C_scon(t, (arith) strlen(t));
				C_mes_end();
			}
			C_ret((arith) 0);
		}
		else if ( (tp = ResultType(df->df_type)) )
		{
			if (!options['R'])
			{
				C_lin((arith) LineNumber);
				C_lol(df->prc_bool);
				C_cal("_nfa");
				C_asp(word_size);
			}
			if (IsTurboString(tp))
			{
				/* Copy the local result string into a static return
				 * block and return its address (EM ret cannot return
				 * a 256-byte aggregate directly).
				 */
				label blk = ++data_label;

				C_df_dlb(blk);
				C_bss_cst(tp->tp_size, (arith) 0, 1);
				C_lal(-tp->tp_size);
				C_loi((arith) 1);		/* srclen */
				C_lal(-tp->tp_size);
				C_adp((arith) 1);		/* src */
				C_loc(TurboStringCap(tp));	/* cap */
				C_lae_dlb(blk, (arith) 0);	/* dst */
				C_cal("_tasc");
				C_asp(2 * pointer_size + 2 * int_size);
				C_lae_dlb(blk, (arith) 0);
				C_ret(pointer_size);
			}
			else if (IsConstructed(tp))
			{
				/* Copy local constructed return value (record/array/set)
				 * into a static return block and return its address.
				 */
				label blk = ++data_label;

				C_df_dlb(blk);
				C_bss_cst(tp->tp_size, (arith) 0, 1);
				if (tp->tp_size > 0 && tp->tp_size % word_size == 0)
				{
					C_lal(-tp->tp_size);
					C_lae_dlb(blk, (arith) 0);
					C_blm(tp->tp_size);
				}
				else if (tp->tp_size > 0)
				{
					C_loc(tp->tp_size);
					C_lae_dlb(blk, (arith) 0);
					C_lal(-tp->tp_size);
					C_cal("_pmove");
					C_asp(2 * pointer_size + int_size);
				}
				C_lae_dlb(blk, (arith) 0);
				C_ret(pointer_size);
			}
			else
			{
				if (tp->tp_size == word_size)
					C_lol(-tp->tp_size);
				else if (tp->tp_size == 2 * word_size)
					C_ldl(-tp->tp_size);
				else
				{
					C_lal(-tp->tp_size);
					C_loi(tp->tp_size);
				}

				C_ret(tp->tp_size);
			}
		}
		else
			C_ret((arith) 0);
	}
	else
	{
		crash("(CodeEndBlock)");
		UNREACHABLE_CODE;
	}

	C_end(-df->prc_vis->sc_scope->sc_off);
	TmpClose();
}

void CodeExpr(struct node *nd, struct desig *ds,
		label true_label)
{
	struct type *tp = nd->nd_type;

	if (tp->tp_fund == T_REAL)
		fp_used = 1;

	switch (nd->nd_class)
	{
	case Value:
		switch (nd->nd_symb)
		{
		case INTEGER:
			if (tp->tp_size > word_size)
				C_ldc(nd->nd_INT);	/* a long constant */
			else
				C_loc(nd->nd_INT);
			break;
		case REAL:
			RomReal(nd);
			C_lae_dlb(nd->nd_RLA, (arith) 0);
			C_loi(tp->tp_size);
			break;
		case STRING:
			if (tp->tp_fund == T_CHAR)
				C_loc(nd->nd_INT);
			else
				C_lae_dlb(nd->nd_SLA, (arith) 0);
			break;
		case NIL:
			C_zer(pointer_size);
			break;
		default:
			crash("(CodeExpr Value)");
			UNREACHABLE_CODE;
		}
		ds->dsg_kind = DSG_LOADED;
		break;

	case Uoper:
		CodeUoper(nd);
		ds->dsg_kind = DSG_LOADED;
		break;

	case Boper:
		CodeBoper(nd, true_label);
		ds->dsg_kind = DSG_LOADED;
		true_label = NO_LABEL;
		break;

	case Set:
	{
		arith *st = nd->nd_set;
		int i;

		ds->dsg_kind = DSG_LOADED;
		if (!st)
		{
			C_zer(tp->tp_size);
			break;
		}
		for (i = tp->tp_size / word_size, st += i; i > 0; i--)
			C_loc(*--st);

	}
		break;

	case Xset:
		CodeSet(nd);
		ds->dsg_kind = DSG_LOADED;
		break;

	case Call:
		CodeCall(nd);
		if (nd->nd_type && IsConstructed(nd->nd_type) && !IsTurboString(nd->nd_type))
		{
			ds->dsg_kind = DSG_PLOADED;
			ds->dsg_offset = 0;
			ds->dsg_packed = 0;
		}
		else
			ds->dsg_kind = DSG_LOADED;
		break;

	case NameOrCall:
	{
		/* actual procedure/function parameter */
		struct node *left = nd->nd_left;
		struct def *df = left->nd_def;

		if (df->df_kind & D_ROUTINE)
		{
			int level = df->df_scope->sc_level;

			if (level <= 0 || (df->df_flags & D_EXTERNAL))
				C_zer(pointer_size);
			else
				C_lxl((arith)(proclevel - level));

			C_lpi(df->prc_name);
			ds->dsg_kind = DSG_LOADED;
			break;
		}
		assert(df->df_kind == D_VARIABLE);
		assert(df->df_type->tp_fund & T_ROUTINE);

		CodeDesig(left, ds);
		break;
	}

	case Arrsel:
		if (nd->nd_symb == UPTO)
		{
			/* ISO 10206 string slice: s[lo..hi] -> _tcpys(blk, 255, s, slen, lo, hi - lo + 1) */
			struct node *snd = nd->nd_left;
			struct node *lo = nd->nd_right->nd_left;
			struct node *hi = nd->nd_right->nd_right;
			arith blk = StrResultBlock();
			arith stmp = NewPtr(0);
			arith lotmp = NewInt(0);

			SaveStringOperand(snd, stmp);
			CodePExpr(lo);
			if (BaseType(lo->nd_type) == long_type)
				Long2Int();
			C_stl(lotmp);
			CodePExpr(hi);
			if (BaseType(hi->nd_type) == long_type)
				Long2Int();
			C_lol(lotmp);
			C_sbi(int_size);
			C_inc(); /* count = hi - lo + 1 */
			C_lol(lotmp); /* start = lo */
			PushStringArg(snd, stmp);
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tcpys");
			C_asp(3 * int_size + 3 * pointer_size);
			FreeInt(lotmp);
			FreePtr(stmp);
			C_lae_dlb(blk, (arith) 0);
			ds->dsg_kind = DSG_LOADED;
			break;
		}
		CodeDesig(nd, ds);
		break;

	case Arrow:
	case Def:
	case LinkDef:
		CodeDesig(nd, ds);
		break;

	case Cast:
	{
		struct node *right = nd->nd_right;

		if (nd->nd_symb == 'Z')
		{
			/* a set of another size (chk_expr.c SetFit): through a
			 * temporary, the high words zero or dropped (the low
			 * word is on top) */
			arith from = right->nd_type->tp_size, to = nd->nd_type->tp_size;
			arith tmp = TmpSpace(from, word_align);

			CodePExpr(right);
			C_lal(tmp);
			C_sti(from);
			if (to > from)
				C_zer(to - from);
			C_lal(tmp);
			C_loi(to < from ? to : from);
			ds->dsg_kind = DSG_LOADED;
			break;
		}
		if (nd->nd_symb == 'P')
		{
			/* implicit string -> PChar (PcharConvert) */
			struct type *st = BaseType(right->nd_type);
			if (st->tp_fund == T_STRINGCONST)
			{
				C_loc(right->nd_SLE);
				CodePExpr(right);
				C_cal("_lit2pc");
				C_asp(pointer_size + int_size);
			}
			else if (st->tp_fund == T_CHAR)
			{
				CodePExpr(right);
				C_cal("_ch2pc");
				C_asp(word_size);
			}
			else
			{
				CodePExpr(right);
				C_cal("_ts2pc");
				C_asp(pointer_size);
			}
			C_lfr(pointer_size);
			ds->dsg_kind = DSG_LOADED;
			break;
		}
		if (nd->nd_symb == 'S')
		{
			/* implicit PChar -> string (PcharConvert) */
			arith blk = StrResultBlock();
			C_lae_dlb(blk, (arith) 0);
			CodePExpr(right);
			C_cal("_pc2ts");
			C_asp(2 * pointer_size);
			C_lae_dlb(blk, (arith) 0);
			ds->dsg_kind = DSG_LOADED;
			break;
		}

		if (nd->nd_symb == '(' && (tp->tp_fund & (T_ARRAY | T_RECORD | T_SET)))
		{
			CodeDesig(right, ds);
			break;
		}
		if (nd->nd_symb == '(' && tp->tp_fund == T_POINTER)
		{
			/* Turbo/FPC PChar(s) / Pointer(s) on ShortString or string literal */
			if (IsTurboString(BaseType(right->nd_type)))
			{
				CodePExpr(right);
				C_cal("_pchar");
				C_asp(pointer_size);
				C_lfr(pointer_size);
			}
			else
				CodePExpr(right);
			ds->dsg_kind = DSG_LOADED;
			break;
		}
		/* convert integer to real */
		CodePExpr(right);
		Int2Real(right->nd_type->tp_size);
		ds->dsg_kind = DSG_LOADED;
		break;
	}
	case IntCoerc:
	{
		/* convert integer to long integer */
		struct node *right = nd->nd_right;

		CodePExpr(right);
		Int2Long();
		ds->dsg_kind = DSG_LOADED;
		break;
	}
	case IntReduc:
	{
		/* convert a long to an integer */
		struct node *right = nd->nd_right;

		CodePExpr(right);
		Long2Int();
		ds->dsg_kind = DSG_LOADED;
		break;
	}
	default:
		crash("(CodeExpr : bad node type)");
		UNREACHABLE_CODE;
	} /* switch class */

	if (true_label)
	{
		/* Only for boolean expressions
		 */
		CodeValue(ds, tp);
		C_zeq(true_label);
	}
}

static void CodeUoper(struct node *nd)
{
	struct type *tp = nd->nd_type;

	if (nd->nd_symb == '^')
	{
		CodeDAddress(nd->nd_right);
		return;
	}

	CodePExpr(nd->nd_right);

	switch (nd->nd_symb)
	{
	case '-':
		assert(tp->tp_fund & T_NUMERIC);
		if (tp->tp_fund == T_INTEGER || tp->tp_fund == T_LONG)
			C_ngi(tp->tp_size);
		else
			C_ngf(tp->tp_size);
		break;

	case NOT:
		if (tp == bool_type)
			C_teq();
		else
			C_com(tp->tp_size);
		break;

	case '(':
	{
		struct type *stp = BaseType(nd->nd_right->nd_type);
		struct type *dtp = BaseType(tp);
		if (stp->tp_size != dtp->tp_size && stp->tp_fund != T_REAL
		    && dtp->tp_fund != T_REAL)
		{
			C_loc(stp->tp_size);
			C_loc(dtp->tp_size);
			C_cii();
		}
		break;
	}

	default:
		crash("(CodeUoper)");
		UNREACHABLE_CODE;
	}
}

/*	truthvalue() serves as an auxiliary function of CodeBoper	*/
static void truthvalue(int relop)
{
	switch (relop)
	{
	case '<':
		C_tlt();
		break;
	case LESSEQUAL:
		C_tle();
		break;
	case '>':
		C_tgt();
		break;
	case GREATEREQUAL:
		C_tge();
		break;
	case '=':
		C_teq();
		break;
	case NOTEQUAL:
		C_tne();
		break;
	default:
		crash("(truthvalue)");
		UNREACHABLE_CODE;
	}
}



static void Operands(struct node *leftop, struct node *rightop)
{
	CodePExpr(leftop);
	CodePExpr(rightop);
}

static void CodeBoper(struct node *expr, /* the expression tree itself	*/
label true_label) /* label to jump to in logical exprs */
{
	struct node *leftop = expr->nd_left;
	struct node *rightop = expr->nd_right;
	struct type *tp = expr->nd_type;

	switch (expr->nd_symb)
	{
	case '+':
		if (IsTurboString(tp))
		{
			CodeStrConcat(expr);
			break;
		}
		if (IsDynArray(tp))
		{
			arith ltmp = NewPtr(0);
			arith rtmp = NewPtr(0);
			arith rvar = 0;

			CodePExpr(leftop);
			CodeAddrToTmp(ltmp);
			if (rightop->nd_class == Xset)
			{
				rvar = TmpSpace(pointer_size, pointer_align);
				C_zer(pointer_size);
				CodeAddrToTmp(rvar);
				C_lal(rvar);
				CodeAddrToTmp(rtmp);
				CodeDynArrLitToTmp(rtmp, tp, rightop);
				CodeAddrFromTmp(rvar);
				CodeAddrToTmp(rtmp);
			}
			else
			{
				CodePExpr(rightop);
				CodeAddrToTmp(rtmp);
			}
			C_loc(tp->arr_elsize);
			CodeAddrFromTmp(rtmp);
			CodeAddrFromTmp(ltmp);
			C_cal("_daconcat");
			C_asp(2 * pointer_size + int_size);
			C_lfr(pointer_size);
			if (rvar)
			{
				/* Free temporary dynamic array literal after concat */
				arith restmp = NewPtr(0);
				CodeAddrToTmp(restmp);
				C_loc(tp->arr_elsize);
				C_loc((arith) 0);
				C_lal(rvar);
				C_cal("_daset");
				C_asp(pointer_size + 2 * int_size);
				CodeAddrFromTmp(restmp);
				FreePtr(restmp);
			}
			FreePtr(rtmp);
			FreePtr(ltmp);
			break;
		}
		Operands(leftop, rightop);
		switch (tp->tp_fund)
		{
		case T_INTEGER:
		case T_LONG:
			C_adi(tp->tp_size);
			break;
		case T_REAL:
			C_adf(tp->tp_size);
			break;
		case T_SET:
			C_ior(tp->tp_size);
			break;
		default:
			crash("(CodeBoper: bad type +)");
		}
		break;

	case SYMDIFF:
		Operands(leftop, rightop);
		C_xor(tp->tp_size);
		break;

	case '-':
		Operands(leftop, rightop);
		switch (tp->tp_fund)
		{
		case T_INTEGER:
		case T_LONG:
			C_sbi(tp->tp_size);
			break;
		case T_REAL:
			C_sbf(tp->tp_size);
			break;
		case T_SET:
			C_com(tp->tp_size);
			C_and(tp->tp_size);
			break;
		default:
			crash("(CodeBoper: bad type -)");
		}
		break;

	case '*':
		Operands(leftop, rightop);
		switch (tp->tp_fund)
		{
		case T_INTEGER:
		case T_LONG:
			C_mli(tp->tp_size);
			break;
		case T_REAL:
			C_mlf(tp->tp_size);
			break;
		case T_SET:
			C_and(tp->tp_size);
			break;
		default:
			crash("(CodeBoper: bad type *)");
		}
		break;

	case '/':
		Operands(leftop, rightop);
		if (tp->tp_fund == T_REAL)
			C_dvf(tp->tp_size);
		else
			crash("(CodeBoper: bad type /)");
		break;

	case POWOP:
		if (tp->tp_fund == T_REAL)
		{
			fp_used = 1;
			CodePExpr(rightop);
			CodePExpr(leftop);
			C_cal("_ppow");
			C_asp(2 * real_size);
			C_lfr(real_size);
		}
		else
		{
			CodePExpr(rightop);
			if (BaseType(rightop->nd_type) == long_type)
				Long2Int();
			CodePExpr(leftop);
			if (BaseType(leftop->nd_type) == long_type)
				Long2Int();
			C_cal("_powi");
			C_asp(2 * int_size);
			C_lfr(int_size);
			if (tp->tp_fund == T_LONG)
				Int2Long();
		}
		break;

	case DIV:
	case MOD:
		Operands(leftop, rightop);
		if (tp->tp_fund == T_INTEGER)
		{
			C_cal(expr->nd_symb == MOD ? "_mdi" : "_dvi");
			C_asp(2 * tp->tp_size);
			C_lfr(tp->tp_size);
		}
		else if (tp->tp_fund == T_LONG)
		{
			C_cal(expr->nd_symb == MOD ? "_mdil" : "_dvil");
			C_asp(2 * tp->tp_size);
			C_lfr(tp->tp_size);
		}
		else
			crash("(CodeBoper: bad type MOD)");
		break;

	case '<':
	case LESSEQUAL:
	case '>':
	case GREATEREQUAL:
	case '=':
	case NOTEQUAL:
		if (IsTurboString(BaseType(leftop->nd_type)) ||
		    IsTurboString(BaseType(rightop->nd_type)) ||
		    IsCharArray(BaseType(leftop->nd_type)) ||
		    IsCharArray(BaseType(rightop->nd_type)))
		{
			CodeStrCompare(expr, true_label);
			break;
		}
		if ((BaseType(leftop->nd_type)->tp_fund & T_ROUTINE)
		    || (BaseType(rightop->nd_type)->tp_fund & T_ROUTINE))
		{
			if (leftop->nd_type == nil_type)
				C_zer(2 * pointer_size);
			else
				CodePExpr(leftop);
			if (rightop->nd_type == nil_type)
				C_zer(2 * pointer_size);
			else
				CodePExpr(rightop);
			C_cms(2 * pointer_size);
			truthvalue(expr->nd_symb);
			if (true_label != NO_LABEL)
				C_zeq(true_label);
			break;
		}
		CodePExpr(leftop);
		CodePExpr(rightop);
		tp = BaseType(rightop->nd_type);

		switch (tp->tp_fund)
		{
		case T_INTEGER:
		case T_LONG:
			C_cmi(tp->tp_size);
			break;
		case T_REAL:
			C_cmf(tp->tp_size);
			break;
		case T_ENUMERATION:
		case T_CHAR:
			C_cmu(word_size);
			break;
		case T_POINTER:
			C_cmp();
			break;

		case T_SET:
			if (expr->nd_symb == GREATEREQUAL)
			{
				/* A >= B is the same as A equals A + B
				 */
				C_dup(2 * tp->tp_size);
				C_asp(tp->tp_size);
				C_ior(tp->tp_size);
				expr->nd_symb = '=';
			}
			else if (expr->nd_symb == LESSEQUAL)
			{
				/* A <= B is the same as A - B = []
				 */
				C_com(tp->tp_size);
				C_and(tp->tp_size);
				C_zer(tp->tp_size);
				expr->nd_symb = '=';
			}
			C_cms(tp->tp_size);
			break;

		case T_STRINGCONST:
		case T_ARRAY:
			C_loc((arith) IsString(tp));
			C_cal("_bcp");
			C_asp(2 * pointer_size + word_size);
			C_lfr(word_size);
			break;

		case T_STRING:
			C_cmp();
			break;

		default:
			crash("(CodeBoper : bad type COMPARE)");
		}
		truthvalue(expr->nd_symb);
		if (true_label != NO_LABEL )
			C_zeq(true_label);
		break;

	case IN:
		/* In this case, evaluate right hand side first! The INN
		 instruction expects the bit number on top of the stack
		 */
		CodePExpr(rightop);
		if (rightop->nd_type != emptyset_type
		    && T51ConstSet(leftop, rightop->nd_type->tp_size))
		{
			/* a constant element of a small set: its bit */
			arith sz = rightop->nd_type->tp_size;

			C_and(sz);
			if (sz != word_size)
			{
				C_zer(sz);
				C_cms(sz);
			}
			C_tne();
		}
		/* (otherwise the element, then one of the forms below) */
		else if ((CodePExpr(leftop), rightop->nd_type == emptyset_type))
			C_and(rightop->nd_type->tp_size);
		else if (InNeedsGuard(leftop, rightop->nd_type))
		{
			/* ISO 7185 6.7.2.5: "i in s" is false when i lies outside
			 * the set's base type; inn would trap (em) or read
			 * outside the set (native targets).
			 */
			arith sz = rightop->nd_type->tp_size;
			arith tmp = NewInt(0);
			label out = ++text_label;
			label done = ++text_label;

			C_stl(tmp);
			C_lol(tmp);	/* unsigned: a negative i is above too */
			C_loc(sz * 8 - 1);
			C_cmu(int_size);
			C_zgt(out);
			C_lol(tmp);
			C_inn(sz);
			C_bra(done);
			C_df_ilb(out);
			C_asp(sz);
			C_loc((arith) 0);
			C_df_ilb(done);
			FreeInt(tmp);
		}
		else
			C_inn(rightop->nd_type->tp_size);

		if (true_label != NO_LABEL )
			C_zeq(true_label);
		break;

	case AND:
	case OR:
		if (tp == bool_type && !options['s'])
		{
			/* Turbo Pascal / FPC {$B-}: the right operand is not
			 * evaluated when the left one decides (ISO 7185 allows
			 * this), so "(p <> nil) and (p^.k = 0)" is safe. */
			label skip = ++text_label;
			label done = ++text_label;

			if (true_label != NO_LABEL)
			{
				/* a condition: jumping code, no Boolean value
				 * (true_label is where to go when it is false) */
				struct desig d1, d2;

				d1 = InitDesig;
				d2 = InitDesig;
				if (expr->nd_symb == AND)
				{
					CodeExpr(leftop, &d1, true_label);
					CodeExpr(rightop, &d2, true_label);
				}
				else
				{
					/* left false: try the right one; true: done */
					CodeExpr(leftop, &d1, skip);
					C_bra(done);
					C_df_ilb(skip);
					CodeExpr(rightop, &d2, true_label);
					C_df_ilb(done);
				}
				break;
			}
			CodePExpr(leftop);
			if (expr->nd_symb == AND)
				C_zeq(skip);
			else
				C_zne(skip);
			CodePExpr(rightop);
			C_bra(done);
			C_df_ilb(skip);
			C_loc((arith) (expr->nd_symb == OR));
			C_df_ilb(done);
			if (true_label != NO_LABEL)
				C_zeq(true_label);
			break;
		}
		/* fall through */
	case XOR:
		Operands(leftop, rightop);
		if (expr->nd_symb == AND)
			C_and(tp->tp_size);
		else if (expr->nd_symb == OR)
			C_ior(tp->tp_size);
		else
			C_xor(tp->tp_size);
		if (true_label != NO_LABEL )
			C_zeq(true_label);
		break;

	case SHL:
	case SHR:
		Operands(leftop, rightop);
		if (expr->nd_symb == SHL)
			C_slu(tp->tp_size);
		else
			C_sru(tp->tp_size);
		break;
	default:
		crash("(CodeBoper Bad operator %s\n)", symbol2str(expr->nd_symb));
	}
}


static void CodeSet(struct node *nd)
{
	struct type *tp = nd->nd_type;

	C_zer(tp->tp_size);
	nd = nd->nd_right;
	while (nd)
	{
		assert(nd->nd_class == Link && nd->nd_symb == ',');

		CodeEl(nd->nd_left, tp);
		nd = nd->nd_right;
	}
}

/* Turbo51's small sets (at most two words, type.c set_type): the set
 * {k} of a constant element k pushed as constants, in place of "loc k;
 * set n" (a runtime call on the 8051 targets) */
static arith T51SetWord(arith k, arith w)
{
	arith bits = word_size * 8, v;

	if( k / bits != w )
		return 0;
	v = (arith) 1 << (k % bits);
	if( word_size == 2 && v >= 32768 )
		v -= 65536;
	return v;
}

static int T51ConstSet(struct node *el, arith sz)
{
	arith k, w;

	if( !T51Bytes() || sz > 2 * word_size || el->nd_class != Value )
		return 0;
	k = el->nd_INT;
	if( k < 0 || k >= sz * 8 )
		return 0;
	for( w = sz / word_size - 1; w >= 0; w-- )
		C_loc(T51SetWord(k, w));
	return 1;
}

static void CodeEl(struct node *nd, struct type *tp)
{
	if (nd->nd_class == Link && nd->nd_symb == UPTO)
	{
		Operands(nd->nd_left, nd->nd_right);
		C_loc(tp->tp_size); /* push size */
		C_cal("_bts"); /* library routine to fill set */
		C_asp(3 * word_size);
	}
	else
	{
		if( !T51ConstSet(nd, tp->tp_size) )	{
			CodePExpr(nd);
			C_set(tp->tp_size);
		}
		C_ior(tp->tp_size);
	}
}

struct oarr_cleanup {
	arith tmp;
	int is_freeable;
	struct node *orig;
	arith len;
	arith elsz;
};

#define MAX_OARR_CLEANUPS 16

static struct type * CodeParameters(struct paramlist *param, struct node *arg,
		struct oarr_cleanup *cleanups, int *nclean)
{
	struct type *tp, *left_tp, *last_tp = (struct type *) 0;
	struct node *left;
	struct desig ds;

	assert(param && arg);

	if (param->next)
		last_tp = CodeParameters(param->next, arg->nd_right, cleanups, nclean);

	tp = TypeOfParam(param);
	left = arg->nd_left;
	left_tp = left->nd_type;

	if (IsConformantArray(tp))
	{
		if (last_tp != tp)
			/* push descriptors only once */
			CodeConfDescr(tp, left_tp);

		while (left->nd_class == Uoper && left->nd_symb == '(')
			left = left->nd_right;
		if (left_tp->tp_fund == T_STRINGCONST)
			C_lae_dlb(left->nd_SLA, (arith) 0);
		else
			CodeDAddress(left);
		return tp;
	}
	if (!options['s'] && IsDynArray(tp))
	{
		if (!IsVarParam(param) && left->nd_class == Xset)
		{
			/* Open-array literal [e1, e2, ...] passed to value/const array of T.
			 * Use TmpSpace (not NewPtr) because C_lal(ptmp) takes its address.
			 */
			arith ptmp = TmpSpace(pointer_size, pointer_align);
			arith atmp = NewPtr(0);

			C_zer(pointer_size);
			CodeAddrToTmp(ptmp);
			C_lal(ptmp);
			CodeAddrToTmp(atmp);
			CodeDynArrLitToTmp(atmp, tp, left);
			FreePtr(atmp);
			if (*nclean < MAX_OARR_CLEANUPS)
			{
				cleanups[*nclean].tmp = ptmp;
				cleanups[*nclean].is_freeable = 0;
				cleanups[*nclean].orig = NULLNODE;
				cleanups[*nclean].len = 0;
				cleanups[*nclean].elsz = 0;
				(*nclean)++;
			}
			CodeAddrFromTmp(ptmp);
			return tp;
		}
		if (left_tp->tp_fund == T_ARRAY && !IsDynArray(left_tp)
		    && !IsConformantArray(left_tp))
		{
			/* Static array passed to open-array parameter (value/const or var).
			 * Use TmpSpace when IsVarParam because C_lal(ptmp) takes its address.
			 */
			arith lo, hi, len;
			int isvar = IsVarParam(param) != 0;
			arith ptmp = isvar ? TmpSpace(pointer_size, pointer_align) : NewPtr(0);

			getbounds(IndexType(left_tp), &lo, &hi);
			len = hi - lo + 1;
			C_loc(left_tp->arr_elsize);
			C_loc(len);
			if (isvar)
				CodeDAddress(left);
			else
				CodePExpr(left);
			C_cal("_dawrap");
			C_asp(pointer_size + 2 * int_size);
			C_lfr(pointer_size);
			CodeAddrToTmp(ptmp);
			if (*nclean < MAX_OARR_CLEANUPS)
			{
				cleanups[*nclean].tmp = ptmp;
				cleanups[*nclean].is_freeable = !isvar;
				cleanups[*nclean].orig = isvar ? left : NULLNODE;
				cleanups[*nclean].len = len;
				cleanups[*nclean].elsz = left_tp->arr_elsize;
				(*nclean)++;
			}
			if (isvar)
				C_lal(ptmp);
			else
				CodeAddrFromTmp(ptmp);
			return tp;
		}
	}
	if (IsVarParam(param))
	{
		CodeDAddress(left);
		return tp;
	}
	if (IsTurboString(tp))
	{
		/* value parameter of a string type: a copy is passed */
		CodeStrParamValue(left, tp);
		return tp;
	}
	if (!options['s'] && IsCharArray(tp)
	    && (left_tp->tp_fund == T_STRINGCONST || left_tp->tp_fund == T_CHAR
	        || IsTurboString(left_tp)
	        || (IsCharArray(left_tp) && (IsCharArray(tp) != IsCharArray(left_tp)
	            || IsPacked(tp) != IsPacked(left_tp)))))
	{
		CodeCharArrParamValue(left, tp);
		return tp;
	}
	if (left_tp->tp_fund == T_STRINGCONST)
	{
		CodePString(left, tp);
		return tp;
	}
	if ((tp->tp_fund & T_ROUTINE) && left_tp == nil_type)
	{
		C_zer(2 * pointer_size);
		return tp;
	}

	ds = InitDesig;
	CodeExpr(left, &ds, NO_LABEL );
	CodeValue(&ds, left_tp);

	RangeCheck(tp, left_tp);
	if (tp == real_type && BaseType(left_tp) == int_type)
		Int2Real(int_size);

	return tp;
}

static void CodeConfDescr(struct type *ftp, struct type *atp)
{
	struct type *elemtp = ftp->arr_elem;

	if (IsConformantArray(elemtp))
		CodeConfDescr(elemtp, atp->arr_elem);

	if (atp->tp_fund == T_STRINGCONST)
	{
		C_loc((arith) 1);
		C_loc(atp->tp_psize - 1);
		C_loc((arith) 1);
	}
	else if (IsConformantArray(atp))
	{
		if (atp->arr_sclevel < proclevel)
		{
			C_lxa((arith) proclevel - atp->arr_sclevel);
			C_adp(atp->arr_cfdescr);
		}
		else
			C_lal(atp->arr_cfdescr);

		C_loi(3 * word_size);
	}
	else
	{ /* normal array */
		assert(atp->tp_fund == T_ARRAY);
		assert(!IsConformantArray(atp));
		C_lae_dlb(ArrDescr(atp), (arith) 0);
		C_loi(3 * word_size);
	}
}

static void CodePString(struct node *nd, struct type *tp)
{
	/* no null padding */
	C_lae_dlb(nd->nd_SLA, (arith) 0);
	C_loi(tp->tp_size);
}

void CodeCall(struct node *nd)
{
	/*	Generate code for a procedure call. Checking of parameters
	 and result is already done.
	 */
	struct node *left = nd->nd_left;
	struct node *right = nd->nd_right;
	struct def *df = (left->nd_class == Def) ? left->nd_def : (struct def *) 0;
	struct type *result_tp;
	struct oarr_cleanup cleanups[MAX_OARR_CLEANUPS];
	int nclean = 0, ci;

	assert(IsProcCall(left));

	if (left->nd_type == std_type)
	{
		CodeStd(nd);
		return;
	}

	if (nd->nd_oop == OOP_NEW)
	{
		/* TClass.Create(...): a zeroed instance with the class's VMT
		 * is self for the constructor, and the value of the call */
		struct objinfo *oi = oop_info(nd->nd_otype);
		arith tmp = NewPtr(0);
		struct paramlist *pl = ParamList(left->nd_type);

		C_lae_dnam(oi->oi_vmtname, (arith) 0);
		C_loc(oi->oi_rec->tp_size);
		C_cal("_cnew");
		C_asp(int_size + pointer_size);
		C_lfr(pointer_size);
		CodeAddrToTmp(tmp);
		if (right && pl && pl->next)
			(void) CodeParameters(pl->next, right, cleanups, &nclean);
		CodeAddrFromTmp(tmp);
		C_cal(df->prc_name);
		C_asp(left->nd_type->prc_nbpar);
		CodeAddrFromTmp(tmp);	/* the value of the call */
		FreePtr(tmp);
	}
	else
	{
	oop_code_call_pre(nd);
	if (right)
		(void) CodeParameters(ParamList(left->nd_type), right, cleanups, &nclean);

	if (df && (df->df_kind & D_ROUTINE)
	    && oop_code_call(nd, left->nd_type->prc_nbpar))
		;	/* a virtual method */
	else if (df && (df->df_kind & D_ROUTINE))
	{
		int level = df->df_scope->sc_level;

		if (level > 0 && !(df->df_flags & D_EXTERNAL))
			C_lxl((arith)(proclevel - level));
		C_cal(df->prc_name);
		C_asp(left->nd_type->prc_nbpar);
	}
	else
	{
		label l1 = ++text_label;
		label l2 = ++text_label;

		/* Push value of procedure/function variable or parameter */
		CodePExpr(left);

		/* Test if value is a global or local procedure/function */
		C_exg(pointer_size);
		C_dup(pointer_size);
		C_zer(pointer_size);
		C_cmp();

		C_zeq(l1);
		/* At this point, on top of the stack the LB */
		C_exg(pointer_size);
		/* Now, the name of the procedure/function */C_cai();
		C_asp(pointer_size + left->nd_type->prc_nbpar);
		C_bra(l2);

		/* value is a global procedure/function */
		C_df_ilb(l1);
		C_asp(pointer_size); /* no LB needed */
		C_cai();
		C_asp(left->nd_type->prc_nbpar);
		C_df_ilb(l2);
	}
	}

	if ( (result_tp = ResultType(left->nd_type)) )
	{
		if (IsTurboString(result_tp))
		{
			/* Copy the returned string into a call-site block so
			 * multiple calls in one expression (e.g. f(1) + f(2))
			 * do not overwrite each other.
			 */
			label blk = ++data_label;
			arith tmp = NewPtr(0);

			C_lfr(pointer_size);
			CodeAddrToTmp(tmp);
			C_df_dlb(blk);
			C_bss_cst(result_tp->tp_size, (arith) 0, 1);
			CodeAddrFromTmp(tmp);
			C_loi((arith) 1);			/* srclen */
			CodeAddrFromTmp(tmp);
			C_adp((arith) 1);			/* src */
			C_loc(TurboStringCap(result_tp));	/* cap */
			C_lae_dlb(blk, (arith) 0);		/* dst */
			C_cal("_tasc");
			C_asp(2 * pointer_size + 2 * int_size);
			FreePtr(tmp);
			C_lae_dlb(blk, (arith) 0);
		}
		else if (IsConstructed(result_tp))
		{
			label blk = ++data_label;

			C_df_dlb(blk);
			C_bss_cst(result_tp->tp_size, (arith) 0, 1);
			C_lfr(pointer_size);
			if (result_tp->tp_size > 0 && result_tp->tp_size % word_size == 0)
			{
				C_lae_dlb(blk, (arith) 0);
				C_blm(result_tp->tp_size);
			}
			else if (result_tp->tp_size > 0)
			{
				arith tmp = NewPtr(0);
				CodeAddrToTmp(tmp);
				C_loc(result_tp->tp_size);
				C_lae_dlb(blk, (arith) 0);
				CodeAddrFromTmp(tmp);
				C_cal("_pmove");
				C_asp(2 * pointer_size + int_size);
				FreePtr(tmp);
			}
			else
				C_asp(pointer_size);
			C_lae_dlb(blk, (arith) 0);
		}
		else
			C_lfr(result_tp->tp_size);
	}

	for (ci = 0; ci < nclean; ci++)
	{
		if (cleanups[ci].orig)
		{
			C_loc(cleanups[ci].elsz);
			C_loc(cleanups[ci].len);
			CodeDAddress(cleanups[ci].orig);
			CodeAddrFromTmp(cleanups[ci].tmp);
			C_cal("_daunwrap");
			C_asp(2 * pointer_size + 2 * int_size);
		}
		else
		{
			CodeAddrFromTmp(cleanups[ci].tmp);
			C_cal("_dafree");
			C_asp(pointer_size);
		}
		if (cleanups[ci].is_freeable)
			FreePtr(cleanups[ci].tmp);
	}
}

static void CodeIncDec(struct node *arg, int req)
{
	/*	inc(v[, n]) and dec(v[, n]): evaluate the designator v only
		once, add or subtract n (default 1), check the range of v's
		type and store the result back.
	 */
	struct node *left = arg->nd_left;
	struct node *amount = arg->nd_right ? arg->nd_right->nd_left : NULLNODE;
	struct type *tp = BaseType(left->nd_type);
	arith size = tp == long_type ? long_size : word_size;
	struct desig ds, val;
	arith tmp = 0;

	ds = InitDesig;
	CodeDesig(left, &ds);
	if (ds.dsg_kind != DSG_FIXED && ds.dsg_kind != DSG_PFIXED)
	{
		/* keep the address in a temporary, so that index
		 * expressions and pointer dereferences are evaluated once
		 */
		CodeAddress(&ds);
		tmp = NewPtr(0);
		if (pointer_size == word_size)
			C_stl(tmp);
		else
			C_sdl(tmp);
		ds.dsg_kind = DSG_PFIXED;
		ds.dsg_name = (char *) 0;
		ds.dsg_offset = tmp;
	}
	val = ds;
	CodeValue(&val, left->nd_type);
	if (tp->tp_fund == T_POINTER)
	{
		struct type *etp = PointedtoType(tp);
		arith stride = (etp == char_type) ? (arith) 1
			: ((etp && etp != error_type && etp->tp_size > 0)
				? align(etp->tp_size, etp->tp_align) : (arith) 1);
		if (amount)
		{
			CodePExpr(amount);
			if (amount->nd_type->tp_size != pointer_size)
			{
				C_loc(amount->nd_type->tp_size);
				C_loc(pointer_size);
				C_cii();
			}
		}
		else
		{
			C_loc((arith) 1);
			if (word_size != pointer_size)
			{
				C_loc(word_size);
				C_loc(pointer_size);
				C_cii();
			}
		}
		if (stride != 1)
		{
			C_loc(stride);
			if (word_size != pointer_size)
			{
				C_loc(word_size);
				C_loc(pointer_size);
				C_cii();
			}
			C_mli(pointer_size);
		}
		if (req == R_DEC)
			C_ngi(pointer_size);
		C_ads(pointer_size);
		CodeStore(&ds, left->nd_type);
		if (tmp)
			FreePtr(tmp);
		return;
	}
	if (amount)
	{
		CodePExpr(amount);
		if (tp == long_type && BaseType(amount->nd_type) != long_type)
			Int2Long();
	}
	else
	{
		C_loc((arith) 1);
		if (tp == long_type)
			Int2Long();
	}
	if (req == R_INC)
		C_adi(size);
	else
		C_sbi(size);
	if (bounded(left->nd_type))
		genrck(left->nd_type);
	CodeStore(&ds, left->nd_type);
	if (tmp)
		FreePtr(tmp);
}

static void CodeStd(struct node *nd)
{
	struct node *arg = nd->nd_right;
	struct node *left;
	struct type *tp;
	int req = nd->nd_left->nd_def->df_value.df_reqname;

	if (req == R_EXIT)
	{
		if (arg && CurrentFuncDef && CurrentFuncDef->prc_res)
		{
			struct node *valnd = arg->nd_left;
			struct type *ltp = ResultType(CurrentFuncDef->df_type);
			struct type *rtp = valnd->nd_type;
			struct node resnd;

			memset(&resnd, 0, sizeof(resnd));
			resnd.nd_class = Def;
			resnd.nd_def = CurrentFuncDef;
			resnd.nd_type = ltp;

			if (IsTurboString(ltp))
			{
				CodeStrAssign(&resnd, valnd);
			}
			else
			{
				struct desig dsr = InitDesig;
				CodeExpr(valnd, &dsr, NO_LABEL);
				if ((rtp->tp_fund & (T_ARRAY | T_RECORD)) && !IsDynArray(rtp))
					CodeAddress(&dsr);
				else
				{
					CodeValue(&dsr, rtp);
					if (ltp == real_type && BaseType(rtp) == int_type)
						Int2Real(rtp->tp_size);
					RangeCheck(ltp, rtp);
				}
				CodeMove(&dsr, &resnd, rtp);
			}
		}
		if (!ExitLabel)
			ExitLabel = ++text_label;
		C_bra(ExitLabel);
		return;
	}
	if (req == R_BREAK)
	{
		if (!BreakLabel)
			BreakLabel = ++text_label;
		C_bra(BreakLabel);
		return;
	}
	if (req == R_CONTINUE)
	{
		if (!ContinueLabel)
			ContinueLabel = ++text_label;
		C_bra(ContinueLabel);
		return;
	}

	left = arg->nd_left;
	tp = BaseType(left->nd_type);
	assert(arg->nd_class == Link && arg->nd_symb == ',');

	switch (req)
	{
	case R_ABS:
		CodePExpr(left);
		if (tp == int_type)
			C_cal("_abi");
		else if (tp == long_type)
			C_cal("_abl");
		else
			C_cal("_abr");
		C_asp(tp->tp_size);
		C_lfr(tp->tp_size);
		break;

	case R_SQR:
		CodePExpr(left);
		C_dup(tp->tp_size);
		if (tp == int_type || tp == long_type)
			C_mli(tp->tp_size);
		else
			C_mlf(real_size);
		break;

	case R_SIN:
	case R_COS:
	case R_EXP:
	case R_LN:
	case R_SQRT:
	case R_ARCTAN:
	case R_LOG10:
	case R_LOG2:
	case R_FRAC:
	case R_INT:
	case R_ARCSIN:
	case R_ARCCOS:
	case R_TAN:
		assert(tp == real_type);
		fp_used = 1;
		CodePExpr(left);
		switch (req)
		{
		case R_SIN:
			C_cal("_sin");
			break;
		case R_COS:
			C_cal("_cos");
			break;
		case R_EXP:
			C_cal("_exp");
			break;
		case R_LN:
			C_cal("_log");
			break;
		case R_SQRT:
			C_cal("_sqt");
			break;
		case R_ARCTAN:
			C_cal("_atn");
			break;
		case R_LOG10:
			C_cal("_plog10");
			break;
		case R_LOG2:
			C_cal("_plog2");
			break;
		case R_FRAC:
			C_cal("_pfrac");
			break;
		case R_INT:
			C_cal("_pint");
			break;
		case R_ARCSIN:
			C_cal("_pasin");
			break;
		case R_ARCCOS:
			C_cal("_pacos");
			break;
		case R_TAN:
			C_cal("_ptan");
			break;
		default:
			crash("(CodeStd)");
			UNREACHABLE_CODE;
		}
		C_asp(real_size);
		C_lfr(real_size);
		break;

	case R_DEGTORAD:
	case R_RADTODEG:
	{
		label flab = ++data_label;
		fp_used = 1;
		C_df_dlb(flab);
		C_rom_fcon(req == R_DEGTORAD ? "0.01745329251994329577" : "57.295779513082320877", real_size);
		CodePExpr(left);
		C_lae_dlb(flab, (arith) 0);
		C_loi(real_size);
		C_mlf(real_size);
		break;
	}

	case R_TRUNC:
		assert(tp == real_type);
		CodePExpr(left);
		Real2Int();
		break;

	case R_ROUND:
		CodePExpr(left);
		if (tp == real_type)
		{
			C_cal("_rnd");
			C_asp(real_size);
			C_lfr(real_size);
			Real2Int();
		}
		else if (tp == long_type)
			Long2Int();
		break;

	case R_ORD:
		CodePExpr(left);
		break;

	case R_LENGTH:
		if (IsPcharType(tp))
		{
			CodePExpr(left);
			C_cal("_pclen");
			C_asp(pointer_size);
			C_lfr(int_size);
		}
		else if (IsDynArray(tp))
		{
			CodePExpr(left);
			C_cal("_dalen");
			C_asp(pointer_size);
			C_lfr(int_size);
		}
		else if (IsConformantArray(tp))
		{
			if (tp->arr_sclevel < proclevel)
			{
				C_lxa((arith)(proclevel - tp->arr_sclevel));
				C_adp(tp->arr_cfdescr + word_size);
				C_loi(word_size);
			}
			else
				C_lol(tp->arr_cfdescr + word_size);
			C_inc();
		}
		else
		{
			/* The length of a string is its element 0; CodePExpr pushes the
			 * address of the array, and loi then loads that byte as an
			 * integer. */
			CodePExpr(left);
			C_loi((arith) 1);
		}
		break;

	case R_HIGH:
		/* Reached only for dynamic arrays (fixed types are folded in ChkHighLow). */
		CodePExpr(left);
		C_cal("_dalen");
		C_asp(pointer_size);
		C_lfr(int_size);
		C_dec();
		break;

	case R_CHR:
		CodePExpr(left);
		genrck(char_type);
		break;

	case R_SUCC:
	case R_PRED:
		CodePExpr(left);
		if (arg->nd_right)
		{
			struct node *step = arg->nd_right->nd_left;
			CodePExpr(step);
			if (tp == long_type && BaseType(step->nd_type) != long_type)
				Int2Long();
		}
		else
		{
			C_loc((arith) 1);
			if (tp == long_type)
				Int2Long();
		}

		if (req == R_SUCC)
			C_adi(tp->tp_size);
		else
			C_sbi(tp->tp_size);

		if (bounded(BaseType(left->nd_type)))
			genrck(BaseType(left->nd_type));
		break;

	case R_ODD:
		CodePExpr(left);
		C_loc((arith) 1);
		if (tp == long_type)
			Int2Long();
		C_and(tp->tp_size);
		if (tp == long_type)
			Long2Int(); /* bool_size == int_size */
		break;

	case R_EOF:
	case R_EOLN:
		CodeDAddress(left);
		if (req == R_EOF)
			C_cal("_efl");
		else
			C_cal("_eln");
		C_asp(pointer_size);
		C_lfr(word_size);
		break;

	case R_REWRITE:
	case R_RESET:
		if (!options['s'] && arg->nd_right)
		{
			struct node *a2 = arg->nd_right->nd_left;
			struct type *t2 = BaseType(a2->nd_type);
			if (IsTurboString(t2) || t2->tp_fund == T_STRINGCONST
			    || t2->tp_fund == T_CHAR || IsCharArray(t2))
			{
				arith tmp = NewPtr(0);
				SaveStringOperand(a2, tmp);
				PushStringArg(a2, tmp);
				CodeDAddress(left);
				C_cal("_pasn");
				C_asp(2 * pointer_size + int_size);
				FreePtr(tmp);
			}
		}
		CodeDAddress(left);
		if (tp == text_type)
			C_loc((arith) 0);
		else
			C_loc(tp->next->tp_psize);
		/* ??? elements of packed size ??? */
		t51_real_files = 1;	/* (lookup.c: _flush) */
		if (req == R_REWRITE)
			C_cal("_cre");
		else
			C_cal("_opn");
		C_asp(pointer_size + word_size);
		break;

	case R_PUT:
	case R_GET:
		CodeDAddress(left);
		if (req == R_PUT)
			C_cal("_put");
		else
			C_cal("_get");
		C_asp(pointer_size);
		break;

	case R_PAGE:
		CodeDAddress(left);
		C_cal("_pag");
		C_asp(pointer_size);
		break;

	case R_PACK:
	{
		struct type *atp = tp;
		struct type *ztp;

		CodeDAddress(left);
		arg = arg->nd_right;
		left = arg->nd_left;
		CodePExpr(left);
		arg = arg->nd_right;
		left = arg->nd_left;
		ztp = left->nd_type;
		CodeDAddress(left);
		if (IsConformantArray(ztp))
		{
			if (ztp->arr_sclevel < proclevel)
			{
				C_lxa((arith) (proclevel - ztp->arr_sclevel));
				C_adp(ztp->arr_cfdescr);
			}
			else
				C_lal(ztp->arr_cfdescr);
		}
		else
			C_lae_dlb(ArrDescr(ztp), (arith) 0);
		if (IsConformantArray(atp))
		{
			if (atp->arr_sclevel < proclevel)
			{
				C_lxa((arith) (proclevel - atp->arr_sclevel));
				C_adp(atp->arr_cfdescr);
			}
			else
				C_lal(atp->arr_cfdescr);
		}
		else
			C_lae_dlb(ArrDescr(atp), (arith) 0);
		C_cal("_pac");
		C_asp(4 * pointer_size + word_size);
		break;
	}

	case R_UNPACK:
	{
		/* change sequence of arguments of the library routine
		 _unp to merge code of R_PACK and R_UNPACK.
		 */
		struct type *atp, *ztp = tp;

		tp = tp->arr_elem;
		if (tp->tp_fund == T_SUBRANGE && tp->sub_lb >= 0)
		{
			C_loc((arith) 1);
		}
		else
			C_loc((arith) 0);
		CodeDAddress(left);
		arg = arg->nd_right;
		left = arg->nd_left;
		CodeDAddress(left);
		atp = left->nd_type;
		arg = arg->nd_right;
		left = arg->nd_left;
		CodePExpr(left);
		if (IsConformantArray(ztp))
		{
			if (ztp->arr_sclevel < proclevel)
			{
				C_lxa((arith) (proclevel - ztp->arr_sclevel));
				C_adp(ztp->arr_cfdescr);
			}
			else
				C_lal(ztp->arr_cfdescr);
		}
		else
			C_lae_dlb(ArrDescr(ztp), (arith) 0);
		if (IsConformantArray(atp))
		{
			if (atp->arr_sclevel < proclevel)
			{
				C_lxa((arith) (proclevel - atp->arr_sclevel));
				C_adp(atp->arr_cfdescr);
			}
			else
				C_lal(atp->arr_cfdescr);
		}
		else
			C_lae_dlb(ArrDescr(atp), (arith) 0);
		C_cal("_unp");
		C_asp(4 * pointer_size + 2 * word_size);
		break;
	}

	case R_NEW:
		if (left->nd_class == Def && left->nd_def->df_kind == D_TYPE)
		{
			arith ptmp = TmpSpace(pointer_size, pointer_align);
			C_lal(ptmp);
			C_loc(PointedtoType(tp)->tp_size);
			C_cal("_new");
			C_asp(pointer_size + word_size);
			CodeAddrFromTmp(ptmp);
			break;
		}
		CodeDAddress(left);
		C_loc(PointedtoType(tp)->tp_size);
		C_cal("_new");
		C_asp(pointer_size + word_size);
		break;

	case R_DISPOSE:
	{
		if ((left->nd_class == Def &&
		     (left->nd_def->df_kind == D_VARIABLE ||
		      left->nd_def->df_kind == D_FIELD)) ||
		    left->nd_class == LinkDef ||
		    left->nd_class == Arrow ||
		    left->nd_class == Arrsel)
		{
			CodeDAddress(left);
		}
		else
		{
			/* ISO 7185 6.6.5.3: dispose() accepts any pointer
			 * expression (e.g. a function call). Materialize it
			 * in an addressable temporary slot for _dis().
			 */
			arith tmp = TmpSpace(pointer_size, pointer_align);
			CodePExpr(left);
			if (pointer_size == word_size)
				C_stl(tmp);
			else
				C_sdl(tmp);
			C_lal(tmp);
		}
		C_loc(PointedtoType(tp)->tp_size);
		C_cal("_dis");
		C_asp(pointer_size + word_size);
		break;
	}

	case R_INC:
	case R_DEC:
		CodeIncDec(arg, req);
		break;

	case R_ASSIGN:
	{
		/* Turbo Pascal assign(f, name): _pasn(f, name, length) */
		struct node* snd = arg->nd_right->nd_left;
		arith tmp;

		if (snd->nd_class == Def && (snd->nd_def->df_kind & D_PROCEDURE))
		{
			/* Turbo51 Assign(f, WriteProc): _asgdrv(f, routine) */
			C_lpi(T51DriverName(snd->nd_def));
			CodeDAddress(left);
			C_cal("_asgdrv");
			C_asp(2 * pointer_size);
			break;
		}
		tmp = NewPtr(0);

		SaveStringOperand(snd, tmp);
		PushStringArg(snd, tmp);
		CodeDAddress(left);
		C_cal("_pasn");
		C_asp(2 * pointer_size + int_size);
		FreePtr(tmp);
		break;
	}

	case R_CLOSE:
		/* Turbo Pascal close(f): flush and close the file */
		CodeDAddress(left);
		C_cal("_cls");
		C_asp(pointer_size);
		break;
	case R_RANDOMIZE:
		CodePExpr(left);	/* the dummy parameter */
		C_cal("_rndize");
		C_asp(int_size);
		break;

	case R_RANDOM:
		CodePExpr(left);
		if (nd->nd_type == real_type)
		{
			/* random: no argument, only the dummy parameter */
			C_cal("_rndr");
			C_asp(int_size);
			C_lfr(real_size);
		}
		else
		{
			C_cal(options['T'] && T51Bytes() ? "_rndmt" : "_rndm");
			C_asp(int_size);
			C_lfr(int_size);
		}
		break;

	case R_PARAMCOUNT:
		CodePExpr(left);	/* the dummy parameter */
		C_cal("argc");
		C_asp(int_size);
		C_lfr(int_size);
		C_loc((arith) 1);
		C_sbi(int_size);
		break;

	case R_PARAMSTR:
	{
		/* paramstr(i): the i-th command line argument as a string */
		arith blk = StrResultBlock();

		C_lae_dlb(blk, (arith) 0);
		CodePExpr(left);
		C_cal("_pstr");
		C_asp(int_size + pointer_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_INTTOSTR:
	{
		arith blk = StrResultBlock();

		C_lae_dlb(blk, (arith) 0);
		CodePExpr(left);
		C_cal("_its");
		C_asp(int_size + pointer_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_UPCASE:
		if (BaseType(left->nd_type)->tp_fund == T_CHAR)
		{
			CodePExpr(left);
			C_cal("_upc");
			C_asp(word_size);
			C_lfr(word_size);
		}
		else
		{
			arith blk = StrResultBlock();
			arith stmp = NewPtr(0);

			SaveStringOperand(left, stmp);
			PushStringArg(left, stmp);
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tups");
			C_asp(2 * pointer_size + 2 * int_size);
			FreePtr(stmp);
			C_lae_dlb(blk, (arith) 0);
		}
		break;

	case R_LOWERCASE:
		if (BaseType(left->nd_type)->tp_fund == T_CHAR)
		{
			CodePExpr(left);
			C_cal("_tlowc");
			C_asp(word_size);
			C_lfr(word_size);
		}
		else
		{
			arith blk = StrResultBlock();
			arith stmp = NewPtr(0);

			SaveStringOperand(left, stmp);
			PushStringArg(left, stmp);
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tlows");
			C_asp(2 * pointer_size + 2 * int_size);
			FreePtr(stmp);
			C_lae_dlb(blk, (arith) 0);
		}
		break;

	case R_STRTOINT:
	{
		arith stmp = NewPtr(0);

		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_sti");
		C_asp(pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_STRTOINTDEF:
	{
		struct node *defnd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(left, stmp);
		CodePExpr(defnd);
		PushStringArg(left, stmp);
		C_cal("_stidef");
		C_asp(pointer_size + 2 * int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_GETTICKCOUNT64:
		C_cal("_gettick");
		C_lfr(int_size);
		break;

	case R_CONCAT:
		if (IsDynArray(BaseType(arg->nd_left->nd_type)))
		{
			struct type *datp = BaseType(arg->nd_left->nd_type);
			arith elsz = datp->arr_elsize;
			arith acc = NewPtr(0);
			struct node *cur = arg->nd_right;
			CodePExpr(arg->nd_left);
			CodeAddrToTmp(acc);
			if (!cur)
			{
				/* Single-arg Concat(a) -> copy of a */
				C_loc(elsz);
				C_zer(pointer_size);
				CodeAddrFromTmp(acc);
				C_cal("_daconcat");
				C_asp(2 * pointer_size + int_size);
				C_lfr(pointer_size);
				CodeAddrToTmp(acc);
			}
			else
			{
				for (; cur; cur = cur->nd_right)
				{
					C_loc(elsz);
					CodePExpr(cur->nd_left);
					CodeAddrFromTmp(acc);
					C_cal("_daconcat");
					C_asp(2 * pointer_size + int_size);
					C_lfr(pointer_size);
					CodeAddrToTmp(acc);
				}
			}
			CodeAddrFromTmp(acc);
			FreePtr(acc);
			break;
		}
	{
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);
		struct node *cur;

		C_loc((arith) 0);
		C_lae_dlb(blk, (arith) 0);
		C_sti((arith) 1);
		for (cur = arg; cur; cur = cur->nd_right)
		{
			struct node *snd = cur->nd_left;
			SaveStringOperand(snd, stmp);
			PushStringArg(snd, stmp);
			C_lae_dlb(blk, (arith) 0);
			C_loi((arith) 1);
			C_lae_dlb(blk, (arith) 0);
			C_adp((arith) 1);
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tcc");
			C_asp(3 * pointer_size + 2 * int_size);
		}
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_FLOOR:
	case R_CEIL:
		fp_used = 1;
		CodePExpr(left);
		if (BaseType(left->nd_type)->tp_fund != T_REAL)
			Int2Real(left->nd_type->tp_size);
		C_cal(req == R_FLOOR ? "_pfloor" : "_pceil");
		C_asp(real_size);
		C_lfr(int_size);
		break;

	case R_POWER:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;

		fp_used = 1;
		CodePExpr(b);
		if (BaseType(b->nd_type)->tp_fund != T_REAL)
			Int2Real(b->nd_type->tp_size);
		CodePExpr(a);
		if (BaseType(a->nd_type)->tp_fund != T_REAL)
			Int2Real(a->nd_type->tp_size);
		C_cal("_ppow");
		C_asp(2 * real_size);
		C_lfr(real_size);
		break;
	}

	case R_ARCTAN2:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;

		fp_used = 1;
		CodePExpr(b);
		if (BaseType(b->nd_type)->tp_fund != T_REAL)
			Int2Real(b->nd_type->tp_size);
		CodePExpr(a);
		if (BaseType(a->nd_type)->tp_fund != T_REAL)
			Int2Real(a->nd_type->tp_size);
		C_cal("_patan2");
		C_asp(2 * real_size);
		C_lfr(real_size);
		break;
	}

	case R_FORMAT:
	{
		struct node *fmtnd = arg->nd_left;
		struct node *alist = arg->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith ftmp = NewPtr(0);
		struct node *cur;

		SaveStringOperand(fmtnd, ftmp);
		PushStringArg(fmtnd, ftmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pfmt_begin");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(ftmp);

		cur = (alist->nd_class == Xset) ? alist->nd_right : arg->nd_right;
		while (cur)
		{
			struct node *el = cur->nd_left;
			struct type *etp = BaseType(el->nd_type);

			if (etp == real_type)
			{
				fp_used = 1;
				CodePExpr(el);
				C_cal("_pfmt_real");
				C_asp(real_size);
			}
			else if (etp == char_type)
			{
				CodePExpr(el);
				C_cal("_pfmt_char");
				C_asp(word_size);
			}
			else if (IsTurboString(etp) || etp->tp_fund == T_STRINGCONST)
			{
				arith stmp = NewPtr(0);
				SaveStringOperand(el, stmp);
				PushStringArg(el, stmp);
				C_cal("_pfmt_str");
				C_asp(pointer_size + int_size);
				FreePtr(stmp);
			}
			else if (IsString(etp))
			{
				C_loc(IsString(etp));
				CodePExpr(el);
				C_cal("_pfmt_str");
				C_asp(pointer_size + int_size);
			}
			else if (etp->tp_fund == T_LONG)
			{
				CodePExpr(el);
				Long2Int();
				C_cal("_pfmt_int");
				C_asp(int_size);
			}
			else if (etp->tp_fund == T_POINTER)
			{
				CodePExpr(el);
				if (pointer_size != int_size)
				{
					C_loc(pointer_size);
					C_loc(int_size);
					C_cii();
				}
				C_cal("_pfmt_int");
				C_asp(int_size);
			}
			else
			{
				CodePExpr(el);
				C_cal("_pfmt_int");
				C_asp(int_size);
			}
			if (alist->nd_class != Xset)
				break;
			cur = cur->nd_right;
		}

		C_cal("_pfmt_end");
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_ERASE:
		CodeDAddress(left);
		C_cal("_perase");
		C_asp(pointer_size);
		break;

	case R_INTTOHEX:
	{
		arith blk = StrResultBlock();
		struct node *dignd = arg->nd_right ? arg->nd_right->nd_left : NULLNODE;

		if (dignd)
			CodePExpr(dignd);
		else
			C_loc((arith) 1);
		CodePExpr(left);
		if (BaseType(left->nd_type) == long_type)
			Long2Int();
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pitoh");
		C_asp(pointer_size + 3 * int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_FLOATTOSTR:
	{
		arith blk = StrResultBlock();

		fp_used = 1;
		CodePExpr(left);
		if (BaseType(left->nd_type)->tp_fund != T_REAL)
			Int2Real(left->nd_type->tp_size);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pfts");
		C_asp(pointer_size + int_size + real_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_STRTOFLOAT:
	{
		arith stmp = NewPtr(0);

		fp_used = 1;
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_pstf");
		C_asp(pointer_size + int_size);
		C_lfr(real_size);
		FreePtr(stmp);
		break;
	}

	case R_TRIM:
	case R_TRIMLEFT:
	case R_TRIMRIGHT:
	case R_NUMB2USA:
	{
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);
		char *fn = (req == R_TRIM) ? "_ptrim"
			: (req == R_TRIMLEFT) ? "_ptriml"
			: (req == R_TRIMRIGHT) ? "_ptrimr"
			: "_pnumb2usa";

		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal(fn);
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_STRINGOFCHAR:
	{
		struct node *cntnd = arg->nd_right->nd_left;
		arith blk = StrResultBlock();

		CodePExpr(cntnd);
		CodePExpr(left);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pstrch");
		C_asp(pointer_size + 3 * int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_DUPESTRING:
	{
		struct node *cntnd = arg->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);

		SaveStringOperand(left, stmp);
		CodePExpr(cntnd);
		PushStringArg(left, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pdupe");
		C_asp(2 * pointer_size + 3 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_NOW:
		fp_used = 1;
		C_cal("_pnow");
		C_lfr(real_size);
		break;

	case R_ENCODEDATE:
	{
		struct node *ynd = arg->nd_left;
		struct node *mnd = arg->nd_right->nd_left;
		struct node *dnd = arg->nd_right->nd_right->nd_left;

		fp_used = 1;
		CodePExpr(dnd);
		CodePExpr(mnd);
		CodePExpr(ynd);
		C_cal("_pencdate");
		C_asp(3 * int_size);
		C_lfr(real_size);
		break;
	}

	case R_INCLUDE:
	case R_EXCLUDE:
	case R_CHANGE:
	{
		struct node *snd = arg->nd_left;
		struct node *end = arg->nd_right->nd_left;
		struct type *stp = BaseType(snd->nd_type);
		struct desig ds = InitDesig, val;
		arith tmp = 0;

		CodeDesig(snd, &ds);
		if (ds.dsg_kind != DSG_FIXED && ds.dsg_kind != DSG_PFIXED)
		{
			CodeAddress(&ds);
			tmp = NewPtr(0);
			CodeAddrToTmp(tmp);
			ds.dsg_kind = DSG_PFIXED;
			ds.dsg_name = (char *) 0;
			ds.dsg_offset = tmp;
		}
		val = ds;
		CodeValue(&val, snd->nd_type);
		if( !T51ConstSet(end, stp->tp_size) )	{
			CodePExpr(end);
			C_set(stp->tp_size);
		}
		if (req == R_INCLUDE)
			C_ior(stp->tp_size);
		else if (req == R_CHANGE)
			C_xor(stp->tp_size);
		else
		{
			C_com(stp->tp_size);
			C_and(stp->tp_size);
		}
		CodeStore(&ds, snd->nd_type);
		if (tmp)
			FreePtr(tmp);
		break;
	}

	case R_ASSIGNED:
		if (BaseType(left->nd_type)->tp_fund & T_ROUTINE)
		{
			CodePExpr(left);
			C_zer(2 * pointer_size);
			C_cms(2 * pointer_size);
			C_tne();
		}
		else
		{
			CodePExpr(left);
			C_zer(pointer_size);
			C_cmp();
			C_tne();
		}
		break;

	case R_GETMEM:
	{
		struct node *nnd = arg->nd_right->nd_left;
		CodePExpr(nnd);
		CodeDAddress(left);
		C_cal("_pgetmem");
		C_asp(pointer_size + int_size);
		break;
	}

	case R_FREEMEM:
		CodeDAddress(left);
		C_cal("_pfreemem");
		C_asp(pointer_size);
		break;

	case R_TRYSTRTOINT:
	{
		struct node *vnd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(left, stmp);
		CodeDAddress(vnd);
		PushStringArg(left, stmp);
		C_cal("_ttrysti");
		C_asp(2 * pointer_size + int_size);
		C_lfr(word_size);
		FreePtr(stmp);
		break;
	}

	case R_FILEEXISTS:
	{
		arith stmp = NewPtr(0);

		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_pfileexists");
		C_asp(pointer_size + int_size);
		C_lfr(word_size);
		FreePtr(stmp);
		break;
	}

	case R_BSF:
	case R_BSR:
		CodePExpr(left);
		if (BaseType(left->nd_type) == long_type)
			Long2Int();
		C_cal(req == R_BSF ? "_pbsf" : "_pbsr");
		C_asp(int_size);
		C_lfr(int_size);
		break;

	case R_SIGN:
	{
		label l_neg = ++text_label;
		label l_pos = ++text_label;
		label l_done = ++text_label;

		CodePExpr(left);
		if (tp == real_type)
		{
			fp_used = 1;
			C_loc((arith) 0);
			Int2Real(int_size);
			C_cmf(real_size);
		}
		else
		{
			C_zer(tp->tp_size);
			C_cmi(tp->tp_size);
		}
		C_dup(word_size);
		C_zlt(l_neg);
		C_zgt(l_pos);
		C_loc((arith) 0);
		C_bra(l_done);
		C_df_ilb(l_neg);
		C_asp(word_size);
		C_loc((arith) -1);
		C_bra(l_done);
		C_df_ilb(l_pos);
		C_loc((arith) 1);
		C_df_ilb(l_done);
		break;
	}

	case R_SINCOS:
	{
		struct node *snd = arg->nd_right->nd_left;
		struct node *cnd = arg->nd_right->nd_right->nd_left;
		arith tx = TmpSpace(real_size, real_align);

		fp_used = 1;
		CodePExpr(left);
		if (tp != real_type)
			Int2Real(left->nd_type->tp_size);
		C_lal(tx);
		C_sti(real_size);
		C_lal(tx);
		C_loi(real_size);
		C_cal("_sin");
		C_asp(real_size);
		C_lfr(real_size);
		CodeDStore(snd);
		C_lal(tx);
		C_loi(real_size);
		C_cal("_cos");
		C_asp(real_size);
		C_lfr(real_size);
		CodeDStore(cnd);
		break;
	}

	case R_FILLWORD:
	{
		struct node *xnd = arg->nd_left;
		struct node *cnt = arg->nd_right->nd_left;
		struct node *val = arg->nd_right->nd_right->nd_left;

		CodePExpr(val);
		if (BaseType(val->nd_type) == long_type)
			Long2Int();
		CodePExpr(cnt);
		CodeDAddress(xnd);
		C_cal("_pfillword");
		C_asp(pointer_size + 2 * int_size);
		break;
	}

	case R_APPEND:
		CodeDAddress(left);
		C_cal("_papp");
		C_asp(pointer_size);
		break;

	case R_CLRSCR:
		C_cal("_pclrscr");
		break;

	case R_GOTOXY:
	{
		struct node *xnd = arg->nd_left;
		struct node *ynd = arg->nd_right->nd_left;
		CodePExpr(ynd);
		CodePExpr(xnd);
		C_cal("_pgotoxy");
		C_asp(2 * int_size);
		break;
	}

	case R_POSEX:
	{
		struct node *sub = arg->nd_left;
		struct node *str = arg->nd_right->nd_left;
		struct node *off = arg->nd_right->nd_right ? arg->nd_right->nd_right->nd_left : NULLNODE;
		arith subtmp = NewPtr(0);
		arith strtmp = NewPtr(0);

		SaveStringOperand(sub, subtmp);
		SaveStringOperand(str, strtmp);
		if (off)
			CodePExpr(off);
		else
			C_loc((arith) 1);
		PushStringArg(str, strtmp);
		PushStringArg(sub, subtmp);
		C_cal("_tposex");
		C_asp(2 * pointer_size + 3 * int_size);
		C_lfr(int_size);
		FreePtr(strtmp);
		FreePtr(subtmp);
		break;
	}

	case R_DATE:
		fp_used = 1;
		C_cal("_pdate");
		C_lfr(real_size);
		break;

	case R_TIME:
		fp_used = 1;
		C_cal("_ptime");
		C_lfr(real_size);
		break;

	case R_DAYOFWEEK:
		fp_used = 1;
		CodePExpr(left);
		if (tp != real_type)
			Int2Real(left->nd_type->tp_size);
		C_cal("_pdow");
		C_asp(real_size);
		C_lfr(int_size);
		break;

	case R_DECODEDATE:
	{
		struct node *dtnd = arg->nd_left;
		struct node *ynd = arg->nd_right->nd_left;
		struct node *mnd = arg->nd_right->nd_right->nd_left;
		struct node *dnd = arg->nd_right->nd_right->nd_right->nd_left;

		fp_used = 1;
		CodeDAddress(dnd);
		CodeDAddress(mnd);
		CodeDAddress(ynd);
		CodePExpr(dtnd);
		if (BaseType(dtnd->nd_type) != real_type)
			Int2Real(dtnd->nd_type->tp_size);
		C_cal("_pdecdate");
		C_asp(real_size + 3 * pointer_size);
		break;
	}

	case R_DECODETIME:
	{
		struct node *dtnd = arg->nd_left;
		struct node *hnd = arg->nd_right->nd_left;
		struct node *mnd = arg->nd_right->nd_right->nd_left;
		struct node *snd = arg->nd_right->nd_right->nd_right->nd_left;
		struct node *msnd = arg->nd_right->nd_right->nd_right->nd_right->nd_left;

		fp_used = 1;
		CodeDAddress(msnd);
		CodeDAddress(snd);
		CodeDAddress(mnd);
		CodeDAddress(hnd);
		CodePExpr(dtnd);
		if (BaseType(dtnd->nd_type) != real_type)
			Int2Real(dtnd->nd_type->tp_size);
		C_cal("_pdectime");
		C_asp(real_size + 4 * pointer_size);
		break;
	}

	case R_ENCODETIME:
	{
		struct node *hnd = arg->nd_left;
		struct node *mnd = arg->nd_right->nd_left;
		struct node *snd = arg->nd_right->nd_right->nd_left;
		struct node *msnd = arg->nd_right->nd_right->nd_right->nd_left;

		fp_used = 1;
		CodePExpr(msnd);
		CodePExpr(snd);
		CodePExpr(mnd);
		CodePExpr(hnd);
		C_cal("_penctime");
		C_asp(4 * int_size);
		C_lfr(real_size);
		break;
	}

	case R_FORMATDATETIME:
	{
		struct node *fmtnd = arg->nd_left;
		struct node *dtnd = arg->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith ftmp = NewPtr(0);

		fp_used = 1;
		SaveStringOperand(fmtnd, ftmp);
		CodePExpr(dtnd);
		if (BaseType(dtnd->nd_type) != real_type)
			Int2Real(dtnd->nd_type->tp_size);
		PushStringArg(fmtnd, ftmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pfmtdt");
		C_asp(2 * pointer_size + 2 * int_size + real_size);
		FreePtr(ftmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_INTPOWER:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;

		fp_used = 1;
		CodePExpr(b);
		CodePExpr(a);
		if (BaseType(a->nd_type) != real_type)
			Int2Real(a->nd_type->tp_size);
		C_cal("_pintpow");
		C_asp(real_size + int_size);
		C_lfr(real_size);
		break;
	}

	case R_SUM:
	{
		struct type *atp = BaseType(left->nd_type);
		int is_real = (nd->nd_type == real_type);
		if (is_real)
			fp_used = 1;
		if (IsDynArray(atp))
		{
			arith atmp = NewPtr(0);
			CodePExpr(left);
			CodeAddrToTmp(atmp);
			CodeAddrFromTmp(atmp);
			C_cal("_dalen");
			C_asp(pointer_size);
			C_lfr(int_size);
			CodeAddrFromTmp(atmp);
			C_cal(is_real ? "_psum_r" : "_psum_i");
			C_asp(pointer_size + int_size);
			C_lfr(is_real ? real_size : int_size);
			FreePtr(atmp);
		}
		else
		{
			arith lo, hi;
			getbounds(IndexType(atp), &lo, &hi);
			C_loc(hi - lo + 1);
			CodePExpr(left);
			C_cal(is_real ? "_psum_r" : "_psum_i");
			C_asp(pointer_size + int_size);
			C_lfr(is_real ? real_size : int_size);
		}
		break;
	}

	case R_IORESULT:
		C_loc((arith) 0);
		break;

	case R_KEYPRESSED:
		C_cal("_pkeypressed");
		C_lfr(word_size);
		break;

	case R_DELAY:
		CodePExpr(left);
		C_cal("_pdelay");
		C_asp(int_size);
		break;

	case R_FILLDWORD:
	{
		struct node *xnd = arg->nd_left;
		struct node *cnt = arg->nd_right->nd_left;
		struct node *val = arg->nd_right->nd_right->nd_left;

		CodePExpr(val);
		if (BaseType(val->nd_type) == long_type)
			Long2Int();
		CodePExpr(cnt);
		CodeDAddress(xnd);
		C_cal("_pfilldword");
		C_asp(pointer_size + 2 * int_size);
		break;
	}

	case R_RENAME:
	{
		struct node *snd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		PushStringArg(snd, stmp);
		CodeDAddress(left);
		C_cal("_prename");
		C_asp(2 * pointer_size + int_size);
		FreePtr(stmp);
		break;
	}

	case R_MIN:
	case R_MAX:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		struct type *rtp = nd->nd_type;
		arith ta = TmpSpace(rtp->tp_size, rtp->tp_align);
		arith tb = TmpSpace(rtp->tp_size, rtp->tp_align);
		label l_pick_b = ++text_label;
		label l_done = ++text_label;

		CodePExpr(a);
		if (rtp == real_type && BaseType(a->nd_type) != real_type)
		{
			fp_used = 1;
			Int2Real(a->nd_type->tp_size);
		}
		else if (rtp == long_type && BaseType(a->nd_type) != long_type)
			Int2Long();
		C_lal(ta);
		C_sti(rtp->tp_size);

		CodePExpr(b);
		if (rtp == real_type && BaseType(b->nd_type) != real_type)
		{
			fp_used = 1;
			Int2Real(b->nd_type->tp_size);
		}
		else if (rtp == long_type && BaseType(b->nd_type) != long_type)
			Int2Long();
		C_lal(tb);
		C_sti(rtp->tp_size);

		C_lal(ta);
		C_loi(rtp->tp_size);
		C_lal(tb);
		C_loi(rtp->tp_size);
		if (rtp == real_type)
		{
			fp_used = 1;
			C_cmf(real_size);
		}
		else
			C_cmi(rtp->tp_size);
		if (req == R_MIN)
			C_zgt(l_pick_b);
		else
			C_zlt(l_pick_b);
		C_lal(ta);
		C_loi(rtp->tp_size);
		C_bra(l_done);
		C_df_ilb(l_pick_b);
		C_lal(tb);
		C_loi(rtp->tp_size);
		C_df_ilb(l_done);
		break;
	}

	case R_SETLENGTH:
	{
		struct node *target = arg->nd_left;
		struct node *n1 = arg->nd_right->nd_left;
		struct type *ttp = BaseType(target->nd_type);

		if (IsTurboString(ttp))
		{
			CodePExpr(n1);
			PushStringBase(target);
			C_sti((arith) 1);
		}
		else if (arg->nd_right->nd_right && arg->nd_right->nd_right->nd_right)
		{
			struct node *n2 = arg->nd_right->nd_right->nd_left;
			struct node *n3 = arg->nd_right->nd_right->nd_right->nd_left;
			C_loc(ttp->arr_elem->arr_elem->arr_elsize);
			CodePExpr(n3);
			CodePExpr(n2);
			CodePExpr(n1);
			CodeDAddress(target);
			C_cal("_daset3");
			C_asp(pointer_size + 4 * int_size);
		}
		else if (arg->nd_right->nd_right)
		{
			struct node *n2 = arg->nd_right->nd_right->nd_left;
			C_loc(ttp->arr_elem->arr_elsize);
			CodePExpr(n2);
			CodePExpr(n1);
			CodeDAddress(target);
			C_cal("_daset2");
			C_asp(pointer_size + 3 * int_size);
		}
		else
		{
			C_loc(ttp->arr_elsize);
			CodePExpr(n1);
			CodeDAddress(target);
			C_cal("_daset");
			C_asp(pointer_size + 2 * int_size);
		}
		break;
	}

	case R_FILLCHAR:
	{
		struct node *xnd = arg->nd_left;
		struct node *cnt = arg->nd_right->nd_left;
		struct node *val = arg->nd_right->nd_right->nd_left;

		CodePExpr(val);
		if (BaseType(val->nd_type) == long_type)
			Long2Int();
		CodePExpr(cnt);
		CodeDAddress(xnd);
		C_cal("_pfillchar");
		C_asp(pointer_size + 2 * int_size);
		break;
	}

	case R_MOVE:
	{
		struct node *src = arg->nd_left;
		struct node *dst = arg->nd_right->nd_left;
		struct node *cnt = arg->nd_right->nd_right->nd_left;

		CodePExpr(cnt);
		CodeDAddress(dst);
		CodeDAddress(src);
		C_cal("_pmove");
		C_asp(2 * pointer_size + int_size);
		break;
	}

	case R_COPY:
		if (IsDynArray(BaseType(arg->nd_left->nd_type)))
		{
			struct type *datp = BaseType(arg->nd_left->nd_type);
			struct node *snd = arg->nd_left;
			struct node *ind = arg->nd_right ? arg->nd_right->nd_left : NULLNODE;
			struct node *nnd = (arg->nd_right && arg->nd_right->nd_right)
				? arg->nd_right->nd_right->nd_left : NULLNODE;
			if (nnd)
				CodePExpr(nnd);
			else
				C_loc(max_int);
			if (ind)
				CodePExpr(ind);
			else
				C_loc((arith) 0);
			C_loc(datp->arr_elsize);
			CodePExpr(snd);
			C_cal("_dacopy");
			C_asp(pointer_size + 3 * int_size);
			C_lfr(pointer_size);
			break;
		}
	{
		/* copy(s, i, n) */
		struct node *snd = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *nnd = arg->nd_right->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		CodePExpr(nnd);
		CodePExpr(ind);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_tcpys");
		C_asp(3 * int_size + 3 * pointer_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_POS:
	{
		/* pos(sub, s) */
		struct node *sub = arg->nd_left;
		struct node *str = arg->nd_right->nd_left;
		arith subtmp = NewPtr(0);
		arith strtmp = NewPtr(0);

		SaveStringOperand(sub, subtmp);
		SaveStringOperand(str, strtmp);
		PushStringArg(str, strtmp);
		PushStringArg(sub, subtmp);
		C_cal("_tpos");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lfr(int_size);
		FreePtr(strtmp);
		FreePtr(subtmp);
		break;
	}

	case R_DELETE:
	{
		/* delete(s, i, n) */
		struct node *snd = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *nnd = arg->nd_right->nd_right->nd_left;
		arith stmp = NewPtr(0);

		CodePExpr(nnd);
		CodePExpr(ind);
		PushStringBase(snd);
		C_cal("_tdels");
		C_asp(2 * int_size + pointer_size);
		break;
	}

	case R_INSERT:
	{
		/* insert(sub, s, i) */
		struct node *sub = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		struct node *ind = arg->nd_right->nd_right->nd_left;
		arith subtmp = NewPtr(0);
		arith stmp = NewPtr(0);

		SaveStringOperand(sub, subtmp);
		SaveStringOperand(snd, stmp);
		CodePExpr(ind);
		CodeAddrFromTmp(stmp);
		PushStringArg(sub, subtmp);
		C_cal("_tins");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		FreePtr(subtmp);
		break;
	}

	case R_STR:
	{
		/* str(v, s) */
		struct node *vnd = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		PushStringBase(snd);
		CodePExpr(vnd);
		C_cal("_its");
		C_asp(int_size + pointer_size);
		break;
	}

	case R_VAL:
	{
		/* val(s, v[, code]) for integer or real v */
		struct node *snd = arg->nd_left;
		struct node *vnd = arg->nd_right->nd_left;
		struct node *cnd = arg->nd_right->nd_right ? arg->nd_right->nd_right->nd_left : NULLNODE;
		arith stmp = NewPtr(0);
		arith dtmp = 0;
		/* Turbo51: a variable kept in one byte gets the runtime's
		 * word through a temporary (lookup.c, T51Narrow) */
		arith vtmp = T51Narrow(vnd->nd_type) ? TmpSpace(int_size, int_align) : 0;
		arith ctmp = cnd && T51Narrow(cnd->nd_type) ? TmpSpace(int_size, int_align) : 0;

		SaveStringOperand(snd, stmp);
		if (ctmp)
			C_lal(ctmp);
		else if (cnd)
			CodeDAddress(cnd);
		else
		{
			dtmp = TmpSpace(int_size, int_align);
			C_lal(dtmp);
		}
		if (vtmp)
			C_lal(vtmp);
		else
			CodeDAddress(vnd);
		PushStringArg(snd, stmp);
		if (BaseType(vnd->nd_type) == real_type)
		{
			fp_used = 1;
			C_cal("_valr");
		}
		else if (long_type && long_size > int_size
			 && BaseType(vnd->nd_type) == long_type)
			C_cal("_tvall");
		else
			C_cal("_tvali");
		C_asp(3 * pointer_size + int_size);
		FreePtr(stmp);
		if (vtmp)
		{
			C_lol(vtmp);
			CodeDStore(vnd);
		}
		if (ctmp)
		{
			C_lol(ctmp);
			CodeDStore(cnd);
		}
		break;
	}

	case R_DIVMOD:
	{
		/* DivMod(a, b, var q, var r): q := a div b; r := a mod b */
		struct node *and = arg->nd_left;
		struct node *bnd = arg->nd_right->nd_left;
		struct node *qnd = arg->nd_right->nd_right->nd_left;
		struct node *rnd = arg->nd_right->nd_right->nd_right->nd_left;
		arith atmp = NewInt(0);
		arith btmp = NewInt(0);

		CodePExpr(and);
		if (BaseType(and->nd_type) == long_type) Long2Int();
		C_stl(atmp);
		CodePExpr(bnd);
		if (BaseType(bnd->nd_type) == long_type) Long2Int();
		C_stl(btmp);

		C_lol(atmp);
		C_lol(btmp);
		C_cal("_dvi");
		C_asp(2 * int_size);
		C_lfr(int_size);
		if (BaseType(qnd->nd_type) == long_type) Int2Long();
		CodeDStore(qnd);

		C_lol(atmp);
		C_lol(btmp);
		C_cal("_mdi");
		C_asp(2 * int_size);
		C_lfr(int_size);
		if (BaseType(rnd->nd_type) == long_type) Int2Long();
		CodeDStore(rnd);

		FreeInt(btmp);
		FreeInt(atmp);
		break;
	}

	case R_READKEY:
		C_cal("_preadkey");
		C_lfr(int_size);
		break;

	case R_SETTEXTBUF:
		/* No-op: ACK libpc manages its own file buffers. */
		break;

	case R_STRINGREPLACE:
	{
		struct node *snd = arg->nd_left;
		struct node *ond = arg->nd_right->nd_left;
		struct node *nnd = arg->nd_right->nd_right->nd_left;
		struct node *fnd = arg->nd_right->nd_right->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0), otmp = NewPtr(0), ntmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		SaveStringOperand(ond, otmp);
		SaveStringOperand(nnd, ntmp);
		CodePExpr(fnd);
		if (fnd->nd_type->tp_fund == T_SET && fnd->nd_type->tp_size > int_size)
			C_asp(fnd->nd_type->tp_size - int_size);
		PushStringArg(nnd, ntmp);
		PushStringArg(ond, otmp);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pstrrep");
		C_asp(4 * pointer_size + 5 * int_size);
		FreePtr(ntmp);
		FreePtr(otmp);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_LEFTSTR:
	{
		struct node *snd = arg->nd_left;
		struct node *cnd = arg->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		CodePExpr(cnd);
		C_loc((arith) 1);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_tcpys");
		C_asp(3 * int_size + 3 * pointer_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_RIGHTSTR:
	{
		struct node *snd = arg->nd_left;
		struct node *cnd = arg->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);
		arith ctmp = NewInt(0);

		SaveStringOperand(snd, stmp);
		CodePExpr(cnd);
		C_stl(ctmp);
		/* start = slen - count + 1, clamped to >= 1 in _tcpys? Push max(1, slen - count + 1) */
		C_lol(ctmp); /* count */
		if (BaseType(snd->nd_type)->tp_fund == T_CHAR)
			C_loc((arith) 1);
		else if (snd->nd_type->tp_fund == T_STRINGCONST)
			C_loc(snd->nd_type->tp_psize);
		else if (IsCharArray(BaseType(snd->nd_type)) && IsPacked(BaseType(snd->nd_type)))
			C_loc(IsCharArray(BaseType(snd->nd_type)));
		else
		{
			CodeAddrFromTmp(stmp);
			C_loi((arith) 1);
		}
		C_lol(ctmp);
		C_sbi(int_size);
		C_inc();
		{
			label ok_lb = ++text_label;
			C_dup(int_size);
			C_loc((arith) 1);
			C_bge(ok_lb);
			C_asp(int_size);
			C_loc((arith) 1);
			C_df_ilb(ok_lb);
		}
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_tcpys");
		C_asp(3 * int_size + 3 * pointer_size);
		FreeInt(ctmp);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	/* === Wave 12 builtins === */
	case R_FINALIZE:
	{
		struct type *ttp = BaseType(left->nd_type);
		if (IsDynArray(ttp))
		{
			C_loc(ttp->arr_elsize);
			C_loc((arith) 0);
			CodeDAddress(left);
			C_cal("_daset");
			C_asp(pointer_size + 2 * int_size);
		}
		break;
	}

	case R_MARK:
		CodeDAddress(left);
		C_cal("_pmark");
		C_asp(pointer_size);
		break;

	case R_RELEASE:
		CodePExpr(left);
		C_cal("_prelease");
		C_asp(pointer_size);
		break;

	case R_INTTOBIN:
	case R_OCTSTR:
	{
		struct node *vnd = arg->nd_left;
		struct node *dnd = arg->nd_right ? arg->nd_right->nd_left : NULLNODE;
		arith blk = StrResultBlock();

		if (req == R_OCTSTR)
		{
			C_loc((arith) 8);
			if (dnd)
			{
				CodePExpr(dnd);
				if (BaseType(dnd->nd_type) == long_type)
					Long2Int();
			}
			else
				C_loc((arith) 1);
			CodePExpr(vnd);
			if (BaseType(vnd->nd_type) == long_type)
				Long2Int();
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_pdec2numb");
			C_asp(pointer_size + 4 * int_size);
		}
		else
		{
			if (dnd)
			{
				CodePExpr(dnd);
				if (BaseType(dnd->nd_type) == long_type)
					Long2Int();
			}
			else
				C_loc((arith) 1);
			CodePExpr(vnd);
			if (BaseType(vnd->nd_type) == long_type)
				Long2Int();
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_pinttobin");
			C_asp(pointer_size + 3 * int_size);
		}
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_DEC2NUMB:
	{
		struct node *vnd = arg->nd_left;
		struct node *lnd = arg->nd_right->nd_left;
		struct node *bnd = arg->nd_right->nd_right->nd_left;
		arith blk = StrResultBlock();

		CodePExpr(bnd);
		CodePExpr(lnd);
		CodePExpr(vnd);
		if (BaseType(vnd->nd_type) == long_type)
			Long2Int();
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pdec2numb");
		C_asp(pointer_size + 4 * int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_HEX2DEC:
	{
		arith stmp = NewPtr(0);
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_phex2dec");
		C_asp(pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_REVERSESTRING:
	case R_QUOTEDSTR:
	{
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal(req == R_REVERSESTRING ? "_prevstr" : "_pquotedstr");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_ANSIREPLACESTR:
	case R_ANSIREPLACETEXT:
	{
		struct node *snd = arg->nd_left;
		struct node *ond = arg->nd_right->nd_left;
		struct node *nnd = arg->nd_right->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0), otmp = NewPtr(0), ntmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		SaveStringOperand(ond, otmp);
		SaveStringOperand(nnd, ntmp);
		C_loc((arith)(req == R_ANSIREPLACETEXT ? 3 : 1)); /* rfReplaceAll [| rfIgnoreCase] */
		PushStringArg(nnd, ntmp);
		PushStringArg(ond, otmp);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pstrrep");
		C_asp(4 * pointer_size + 5 * int_size);
		FreePtr(ntmp);
		FreePtr(otmp);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_COMPARETEXT:
	case R_SAMETEXT:
	case R_COMPARESTR:
	case R_SAMESTR:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		arith atmp = NewPtr(0), btmp = NewPtr(0);
		int cs = (req == R_COMPARESTR || req == R_SAMESTR) ? 1 : 0;

		SaveStringOperand(a, atmp);
		SaveStringOperand(b, btmp);
		C_loc((arith) cs);
		PushStringArg(b, btmp);
		PushStringArg(a, atmp);
		C_cal("_pcmptext");
		C_asp(2 * pointer_size + 3 * int_size);
		C_lfr(int_size);
		if (req == R_SAMETEXT || req == R_SAMESTR)
			C_teq();
		FreePtr(btmp);
		FreePtr(atmp);
		break;
	}

	case R_DELCHARS:
	{
		struct node *snd = arg->nd_left;
		struct node *cnd = arg->nd_right->nd_left;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		CodePExpr(cnd);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pdelchars");
		C_asp(2 * pointer_size + 3 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_PADLEFT:
	case R_PADRIGHT:
	{
		struct node *snd, *wnd, *cnd = NULLNODE;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);
		int is_addchar = nd->nd_left->nd_IDF
			&& (!strcmp(nd->nd_left->nd_IDF->id_text, "addchar")
			    || !strcmp(nd->nd_left->nd_IDF->id_text, "addcharr"));

		if (is_addchar)
		{
			cnd = arg->nd_left;
			snd = arg->nd_right->nd_left;
			wnd = arg->nd_right->nd_right->nd_left;
		}
		else
		{
			snd = arg->nd_left;
			wnd = arg->nd_right->nd_left;
			if (arg->nd_right->nd_right)
				cnd = arg->nd_right->nd_right->nd_left;
		}
		SaveStringOperand(snd, stmp);
		C_loc((arith)(req == R_PADRIGHT ? 1 : 0));
		if (cnd)
			CodePExpr(cnd);
		else
			C_loc((arith) ' ');
		CodePExpr(wnd);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_ppadstr");
		C_asp(2 * pointer_size + 5 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_RPOS:
	{
		struct node *sub = arg->nd_left;
		struct node *str = arg->nd_right->nd_left;
		arith stmp = NewPtr(0), btmp = NewPtr(0);

		SaveStringOperand(sub, stmp);
		SaveStringOperand(str, btmp);
		PushStringArg(str, btmp);
		PushStringArg(sub, stmp);
		C_cal("_prpos");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lfr(int_size);
		FreePtr(btmp);
		FreePtr(stmp);
		break;
	}

	case R_INDEX:
	{
		/* ISO 10206 index(s, sub) == Pos(sub, s) */
		struct node *str = arg->nd_left;
		struct node *sub = arg->nd_right->nd_left;
		arith stmp = NewPtr(0), btmp = NewPtr(0);

		SaveStringOperand(str, stmp);
		SaveStringOperand(sub, btmp);
		PushStringArg(str, stmp);
		PushStringArg(sub, btmp);
		C_cal("_tpos");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lfr(int_size);
		FreePtr(btmp);
		FreePtr(stmp);
		break;
	}

	case R_COUNTCHAR:
	{
		struct node *snd = arg->nd_left;
		struct node *cnd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		CodePExpr(cnd);
		PushStringArg(snd, stmp);
		C_cal("_pcountch");
		C_asp(pointer_size + 2 * int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_STRLEN:
		if (BaseType(left->nd_type)->tp_fund == T_POINTER)
		{
			CodePExpr(left);
			C_cal("_pstrlen");
			C_asp(pointer_size);
			C_lfr(int_size);
		}
		else if (IsTurboString(BaseType(left->nd_type)))
		{
			CodePExpr(left);
			C_loi((arith) 1);
		}
		else if (left->nd_type->tp_fund == T_STRINGCONST)
			C_loc(left->nd_SLE);
		else if (BaseType(left->nd_type) == char_type)
			C_loc((arith) 1);
		else
			C_loc(IsCharArray(BaseType(left->nd_type)));
		break;

	case R_SUBSTR:
	{
		struct node *snd = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *cnd = arg->nd_right->nd_right ? arg->nd_right->nd_right->nd_left : NULLNODE;
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		if (cnd)
			CodePExpr(cnd);
		else
			C_loc((arith) 255);
		CodePExpr(ind);
		PushStringArg(snd, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_tcpys");
		C_asp(3 * int_size + 3 * pointer_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_BOOLTOSTR:
	{
		struct node *bnd = arg->nd_left;
		struct node *wnd = arg->nd_right ? arg->nd_right->nd_left : NULLNODE;
		arith blk = StrResultBlock();

		if (wnd)
			CodePExpr(wnd);
		else
			C_loc((arith) 0);
		CodePExpr(bnd);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pbool2str");
		C_asp(pointer_size + 3 * int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_STRTOBOOL:
	{
		arith stmp = NewPtr(0);
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_pstr2bool");
		C_asp(pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_FLOATTOSTRF:
	{
		struct node *vnd = arg->nd_left;
		struct node *fnd = arg->nd_right->nd_left;
		struct node *pnd = arg->nd_right->nd_right->nd_left;
		struct node *dnd = arg->nd_right->nd_right->nd_right->nd_left;
		arith blk = StrResultBlock();

		fp_used = 1;
		CodePExpr(dnd);
		CodePExpr(pnd);
		CodePExpr(fnd);
		CodePExpr(vnd);
		if (BaseType(vnd->nd_type) != real_type)
			Int2Real(vnd->nd_type->tp_size);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pf2sf");
		C_asp(pointer_size + 4 * int_size + real_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_STRTOFLOATDEF:
	{
		struct node *snd = arg->nd_left;
		struct node *dnd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		fp_used = 1;
		SaveStringOperand(snd, stmp);
		CodePExpr(dnd);
		if (BaseType(dnd->nd_type) != real_type)
			Int2Real(dnd->nd_type->tp_size);
		PushStringArg(snd, stmp);
		C_cal("_pstfdef");
		C_asp(pointer_size + int_size + real_size);
		C_lfr(real_size);
		FreePtr(stmp);
		break;
	}

	case R_TRYSTRTOFLOAT:
	{
		struct node *snd = arg->nd_left;
		struct node *vnd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		fp_used = 1;
		SaveStringOperand(snd, stmp);
		CodeDAddress(vnd);
		PushStringArg(snd, stmp);
		C_cal("_ptrystf");
		C_asp(2 * pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_RANDOMRANGE:
	{
		/* lo + _prandi(hi - lo) */
		struct node *lo = arg->nd_left;
		struct node *hi = arg->nd_right->nd_left;
		arith ltmp = NewInt(0);

		CodePExpr(lo);
		C_stl(ltmp);
		CodePExpr(hi);
		C_lol(ltmp);
		C_sbi(int_size);
		C_cal("_rndm");
		C_asp(int_size);
		C_lfr(int_size);
		C_lol(ltmp);
		C_adi(int_size);
		FreeInt(ltmp);
		break;
	}

	case R_RANDG:
	case R_FMOD:
	case R_HYPOT:
	case R_LOGN:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		const char *fn = (req == R_RANDG) ? "_prandg"
			: (req == R_FMOD) ? "_pfmod"
			: (req == R_HYPOT) ? "_phypot" : "_plogn";

		fp_used = 1;
		CodePExpr(b);
		if (BaseType(b->nd_type) != real_type)
			Int2Real(b->nd_type->tp_size);
		CodePExpr(a);
		if (BaseType(a->nd_type) != real_type)
			Int2Real(a->nd_type->tp_size);
		C_cal((char *)fn);
		C_asp(2 * real_size);
		C_lfr(real_size);
		break;
	}

	case R_COSH:
	case R_SINH:
	case R_TANH:
	{
		const char *fn = (req == R_COSH) ? "_pcosh"
			: (req == R_SINH) ? "_psinh" : "_ptanh";
		fp_used = 1;
		CodePExpr(left);
		if (BaseType(left->nd_type) != real_type)
			Int2Real(left->nd_type->tp_size);
		C_cal((char *)fn);
		C_asp(real_size);
		C_lfr(real_size);
		break;
	}

	case R_ISNAN:
	case R_ISINFINITE:
		fp_used = 1;
		CodePExpr(left);
		if (BaseType(left->nd_type) != real_type)
			Int2Real(left->nd_type->tp_size);
		C_cal(req == R_ISNAN ? "_pisnan" : "_pisinf");
		C_asp(real_size);
		C_lfr(int_size);
		break;

	case R_CARD:
	case R_POPCNT:
		if (left->nd_type && left->nd_type->tp_fund == T_SET)
		{
			arith ssz = left->nd_type->tp_size;
			arith stmp = TmpSpace(ssz, left->nd_type->tp_align);
			CodePExpr(left);
			C_lal(stmp);
			C_sti(ssz);
			C_loc(ssz);
			C_lal(stmp);
			C_cal("_psetcnt");
			C_asp(pointer_size + int_size);
			C_lfr(int_size);
			break;
		}
		/* fall through for integer PopCnt */
	case R_SWAP:
	case R_SWAPENDIAN:
	case R_NTOBE:
	case R_NTOLE:
	{
		const char *fn = (req == R_POPCNT) ? "_ppopcnt"
			: (req == R_SWAP) ? "_pswap16"
			: (req == R_SWAPENDIAN) ? "_pswap32"
			: (req == R_NTOBE) ? "_pntobe" : "_pntole";
		CodePExpr(left);
		if (BaseType(left->nd_type) == long_type)
			Long2Int();
		C_cal((char *)fn);
		C_asp(int_size);
		C_lfr(int_size);
		break;
	}

	case R_HI:
		CodePExpr(left);
		if (BaseType(left->nd_type) == long_type)
			Long2Int();
		C_loc((arith) 8);
		C_sru(int_size);
		C_loc((arith) 255);
		C_and(int_size);
		break;

	case R_LO:
		CodePExpr(left);
		if (BaseType(left->nd_type) == long_type)
			Long2Int();
		C_loc((arith) 255);
		C_and(int_size);
		break;

	case R_BCD:
		/* 10q + r to 16q + r: x + 6 (x div 10) */
		CodePExpr(left);
		C_dup(int_size);
		C_loc((arith) 10);
		C_dvu(int_size);
		C_loc((arith) 6);
		C_mlu(int_size);
		C_adu(int_size);
		break;

	case R_IFTHEN:
	{
		struct node *cnd = arg->nd_left;
		struct node *a = arg->nd_right->nd_left;
		struct node *b = arg->nd_right->nd_right ? arg->nd_right->nd_right->nd_left : NULLNODE;
		struct type *rtp = nd->nd_type;
		label l_false = ++text_label, l_done = ++text_label;

		if (IsTurboString(rtp))
		{
			arith blk = StrResultBlock();
			arith stmp = NewPtr(0);
			CodePExpr(cnd);
			C_zeq(l_false);
			SaveStringOperand(a, stmp);
			PushStringArg(a, stmp);
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tasc");
			C_asp(2 * pointer_size + 2 * int_size);
			C_bra(l_done);
			C_df_ilb(l_false);
			if (b)
			{
				SaveStringOperand(b, stmp);
				PushStringArg(b, stmp);
				C_loc(TurboStringCap(turbo_string255_type));
				C_lae_dlb(blk, (arith) 0);
				C_cal("_tasc");
				C_asp(2 * pointer_size + 2 * int_size);
			}
			else
			{
				C_loc((arith) 0);
				C_lae_dlb(blk, (arith) 0);
				C_sti((arith) 1);
			}
			C_df_ilb(l_done);
			FreePtr(stmp);
			C_lae_dlb(blk, (arith) 0);
		}
		else
		{
			CodePExpr(cnd);
			C_zeq(l_false);
			CodePExpr(a);
			if (rtp == real_type && BaseType(a->nd_type) != real_type)
				Int2Real(a->nd_type->tp_size);
			C_bra(l_done);
			C_df_ilb(l_false);
			if (b)
			{
				CodePExpr(b);
				if (rtp == real_type && BaseType(b->nd_type) != real_type)
					Int2Real(b->nd_type->tp_size);
			}
			else if (rtp == real_type)
				C_zer(real_size);
			else
				C_loc((arith) 0);
			C_df_ilb(l_done);
		}
		break;
	}

	case R_INRANGE:
	{
		struct node *v = arg->nd_left;
		struct node *lo = arg->nd_right->nd_left;
		struct node *hi = arg->nd_right->nd_right->nd_left;
		int is_real = (BaseType(v->nd_type) == real_type
			|| BaseType(lo->nd_type) == real_type
			|| BaseType(hi->nd_type) == real_type);
		label l_no = ++text_label, l_done = ++text_label;

		if (is_real)
		{
			arith vt = TmpSpace(real_size, real_align);
			fp_used = 1;
			CodePExpr(v);
			if (BaseType(v->nd_type) != real_type) Int2Real(v->nd_type->tp_size);
			C_lal(vt); C_sti(real_size);
			C_lal(vt); C_loi(real_size);
			CodePExpr(lo);
			if (BaseType(lo->nd_type) != real_type) Int2Real(lo->nd_type->tp_size);
			C_cmf(real_size); C_zlt(l_no);
			C_lal(vt); C_loi(real_size);
			CodePExpr(hi);
			if (BaseType(hi->nd_type) != real_type) Int2Real(hi->nd_type->tp_size);
			C_cmf(real_size); C_zgt(l_no);
			C_loc((arith) 1); C_bra(l_done);
			C_df_ilb(l_no); C_loc((arith) 0);
			C_df_ilb(l_done);
		}
		else
		{
			arith vt = NewInt(0);
			CodePExpr(v); C_stl(vt);
			C_lol(vt); CodePExpr(lo); C_blt(l_no);
			C_lol(vt); CodePExpr(hi); C_bgt(l_no);
			C_loc((arith) 1); C_bra(l_done);
			C_df_ilb(l_no); C_loc((arith) 0);
			C_df_ilb(l_done);
			FreeInt(vt);
		}
		break;
	}

	case R_ENSURERANGE:
	{
		struct node *v = arg->nd_left;
		struct node *lo = arg->nd_right->nd_left;
		struct node *hi = arg->nd_right->nd_right->nd_left;
		int is_real = (nd->nd_type == real_type);
		label l_chkhi = ++text_label, l_done = ++text_label;

		if (is_real)
		{
			arith vt = TmpSpace(real_size, real_align);
			arith lt = TmpSpace(real_size, real_align);
			arith ht = TmpSpace(real_size, real_align);
			fp_used = 1;
			CodePExpr(v); if (BaseType(v->nd_type) != real_type) Int2Real(v->nd_type->tp_size);
			C_lal(vt); C_sti(real_size);
			CodePExpr(lo); if (BaseType(lo->nd_type) != real_type) Int2Real(lo->nd_type->tp_size);
			C_lal(lt); C_sti(real_size);
			CodePExpr(hi); if (BaseType(hi->nd_type) != real_type) Int2Real(hi->nd_type->tp_size);
			C_lal(ht); C_sti(real_size);
			C_lal(vt); C_loi(real_size);
			C_lal(lt); C_loi(real_size);
			C_cmf(real_size); C_zge(l_chkhi);
			C_lal(lt); C_loi(real_size); C_bra(l_done);
			C_df_ilb(l_chkhi);
			C_lal(vt); C_loi(real_size);
			C_lal(ht); C_loi(real_size);
			C_cmf(real_size); C_zle(l_done);
			C_lal(ht); C_loi(real_size);
			{
				label l_ret = ++text_label;
				C_bra(l_ret);
				C_df_ilb(l_done);
				C_lal(vt); C_loi(real_size);
				C_df_ilb(l_ret);
			}
		}
		else
		{
			arith vt = NewInt(0), lt = NewInt(0), ht = NewInt(0);
			label l_ret = ++text_label;
			CodePExpr(v); C_stl(vt);
			CodePExpr(lo); C_stl(lt);
			CodePExpr(hi); C_stl(ht);
			C_lol(vt); C_lol(lt); C_bge(l_chkhi);
			C_lol(lt); C_bra(l_ret);
			C_df_ilb(l_chkhi);
			C_lol(vt); C_lol(ht); C_ble(l_done);
			C_lol(ht); C_bra(l_ret);
			C_df_ilb(l_done);
			C_lol(vt);
			C_df_ilb(l_ret);
			FreeInt(ht); FreeInt(lt); FreeInt(vt);
		}
		break;
	}

	case R_ISLEAPYEAR:
		CodePExpr(left);
		C_cal("_pisleap");
		C_asp(int_size);
		C_lfr(int_size);
		break;

	case R_GETDATE:
	case R_GETTIME:
	{
		struct node *a1 = arg->nd_left;
		struct node *a2 = arg->nd_right->nd_left;
		struct node *a3 = arg->nd_right->nd_right->nd_left;
		struct node *a4 = arg->nd_right->nd_right->nd_right->nd_left;
		arith t1 = TmpSpace(int_size, int_align);
		arith t2 = TmpSpace(int_size, int_align);
		arith t3 = TmpSpace(int_size, int_align);
		arith t4 = TmpSpace(int_size, int_align);

		C_lal(t4); C_lal(t3); C_lal(t2); C_lal(t1);
		C_cal(req == R_GETDATE ? "_pgetdate" : "_pgettime");
		C_asp(4 * pointer_size);
		C_lol(t1); RangeCheck(a1->nd_type, int_type); CodeDStore(a1);
		C_lol(t2); RangeCheck(a2->nd_type, int_type); CodeDStore(a2);
		C_lol(t3); RangeCheck(a3->nd_type, int_type); CodeDStore(a3);
		C_lol(t4); RangeCheck(a4->nd_type, int_type); CodeDStore(a4);
		break;
	}

	case R_DAYSBETWEEN:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		fp_used = 1;
		CodePExpr(b);
		if (BaseType(b->nd_type) != real_type) Int2Real(b->nd_type->tp_size);
		CodePExpr(a);
		if (BaseType(a->nd_type) != real_type) Int2Real(a->nd_type->tp_size);
		C_cal("_pdaysbetween");
		C_asp(2 * real_size);
		C_lfr(int_size);
		break;
	}

	case R_WEEKSINYEAR:
		CodePExpr(left);
		if (BaseType(left->nd_type) == real_type)
		{
			fp_used = 1;
			C_cal("_pweeksinyear_dt");
			C_asp(real_size);
		}
		else
		{
			C_cal("_pweeksinyear");
			C_asp(int_size);
		}
		C_lfr(int_size);
		break;

	case R_STRTODATE:
	{
		arith stmp = NewPtr(0);
		fp_used = 1;
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_pstr2date");
		C_asp(pointer_size + int_size);
		C_lfr(real_size);
		FreePtr(stmp);
		break;
	}

	case R_SCANDATETIME:
	{
		struct node *fnd = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		arith ftmp = NewPtr(0), stmp = NewPtr(0);
		fp_used = 1;
		SaveStringOperand(fnd, ftmp);
		SaveStringOperand(snd, stmp);
		PushStringArg(snd, stmp);
		PushStringArg(fnd, ftmp);
		C_cal("_pscandt");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lfr(real_size);
		FreePtr(stmp);
		FreePtr(ftmp);
		break;
	}

	case R_GETTIMESTAMP:
		CodeDAddress(left);
		C_cal("_pgetts");
		C_asp(pointer_size);
		break;

	case R_CLOCK:
		C_cal("_pclock");
		C_lfr(int_size);
		break;

	case R_WHEREXY:
		C_loc((arith) 1);
		break;

	case R_CRTNOOP:
		break;

	case R_FILESIZE:
	case R_FILEPOS:
		CodeDAddress(left);
		C_cal(req == R_FILESIZE ? "_pfilesize" : "_pfilepos");
		C_asp(pointer_size);
		C_lfr(int_size);
		break;

	case R_SEEK:
	{
		struct node *fnd = arg->nd_left;
		struct node *pnd = arg->nd_right->nd_left;
		CodePExpr(pnd);
		if (BaseType(pnd->nd_type) == long_type)
			Long2Int();
		CodeDAddress(fnd);
		C_cal("_pseek");
		C_asp(pointer_size + int_size);
		break;
	}

	case R_TRUNCATE:
		CodeDAddress(left);
		C_cal("_ptruncate");
		C_asp(pointer_size);
		break;

	case R_GETTEMPFILENAME:
	{
		arith blk = StrResultBlock();
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pgettmpfn");
		C_asp(pointer_size + int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_EXECUTEPROCESS:
	{
		arith stmp = NewPtr(0);
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_pexecproc");
		C_asp(pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_GETENV:
	{
		arith blk = StrResultBlock();
		arith stmp = NewPtr(0);
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_pgetenv");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	/* Exception & TStringList runtime calls */
	case R_EXC_CREATE:
		if (left && left->nd_type
		    && (IsTurboString(BaseType(left->nd_type))
		        || left->nd_type->tp_fund == T_STRINGCONST
		        || BaseType(left->nd_type) == char_type
		        || IsCharArray(BaseType(left->nd_type))))
		{
			arith stmp = NewPtr(0);
			SaveStringOperand(left, stmp);
			PushStringArg(left, stmp);
			C_cal("_pexc_create");
			C_asp(pointer_size + int_size);
			C_lfr(pointer_size);
			FreePtr(stmp);
		}
		else
		{
			C_loc((arith) 0);
			C_zer(pointer_size);
			C_cal("_pexc_create");
			C_asp(pointer_size + int_size);
			C_lfr(pointer_size);
		}
		break;

	case R_TSL_CREATE:
		C_cal("_tsl_create");
		C_lfr(pointer_size);
		break;

	case R_TSL_FREE:
	case R_TSL_CLEAR:
	case R_TSL_SORT:
		CodePExpr(left);
		C_cal(req == R_TSL_FREE ? "_tsl_free"
			: (req == R_TSL_CLEAR ? "_tsl_clear" : "_tsl_sort"));
		C_asp(pointer_size);
		break;

	case R_TSL_ADD:
	case R_TSL_INDEXOF:
	{
		struct node *sl = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		PushStringArg(snd, stmp);
		CodePExpr(sl);
		C_cal(req == R_TSL_ADD ? "_tsl_add" : "_tsl_indexof");
		C_asp(2 * pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_TSL_DELETE:
	{
		struct node *sl = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		CodePExpr(ind);
		CodePExpr(sl);
		C_cal("_tsl_delete");
		C_asp(pointer_size + int_size);
		break;
	}

	case R_TSL_FIND:
	{
		struct node *sl = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		struct node *ind = arg->nd_right->nd_right->nd_left;
		arith stmp = NewPtr(0);
		arith itmp = TmpSpace(int_size, int_align);

		SaveStringOperand(snd, stmp);
		C_lal(itmp);
		PushStringArg(snd, stmp);
		CodePExpr(sl);
		C_cal("_tsl_find");
		C_asp(3 * pointer_size + int_size);
		C_lfr(int_size);
		{
			arith rtmp = NewInt(0);
			C_stl(rtmp);
			C_lol(itmp);
			RangeCheck(ind->nd_type, int_type);
			CodeDStore(ind);
			C_lol(rtmp);
			FreeInt(rtmp);
		}
		FreePtr(stmp);
		break;
	}

	case R_TSL_LOAD:
	case R_TSL_SAVE:
	{
		struct node *sl = arg->nd_left;
		struct node *fnd = arg->nd_right->nd_left;
		arith ftmp = NewPtr(0);

		SaveStringOperand(fnd, ftmp);
		PushStringArg(fnd, ftmp);
		CodePExpr(sl);
		C_cal(req == R_TSL_LOAD ? "_tsl_load" : "_tsl_save");
		C_asp(2 * pointer_size + int_size);
		FreePtr(ftmp);
		break;
	}

	case R_TSL_GET:
	{
		struct node *sl = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		arith blk = StrResultBlock();

		CodePExpr(ind);
		CodePExpr(sl);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		C_cal("_tsl_get");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_TSL_SET:
	{
		struct node *sl = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *snd = arg->nd_right->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		PushStringArg(snd, stmp);
		CodePExpr(ind);
		CodePExpr(sl);
		C_cal("_tsl_set");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		break;
	}

	case R_TSL_GETTEXT:
	case R_TSL_GETCOMMA:
	case R_TSL_GETDELIM:
	{
		arith blk = StrResultBlock();
		if (req == R_TSL_GETTEXT)
		{
			CodePExpr(left);
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tsl_gettext");
			C_asp(2 * pointer_size + int_size);
		}
		else
		{
			C_loc((arith)(req == R_TSL_GETCOMMA ? ',' : 0));
			CodePExpr(left);
			C_loc(TurboStringCap(turbo_string255_type));
			C_lae_dlb(blk, (arith) 0);
			C_cal("_tsl_getdelim");
			C_asp(2 * pointer_size + 2 * int_size);
		}
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_TSL_SETTEXT:
	case R_TSL_SETCOMMA:
	case R_TSL_SETDELIM:
	{
		struct node *sl = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);

		SaveStringOperand(snd, stmp);
		if (req == R_TSL_SETTEXT)
		{
			PushStringArg(snd, stmp);
			CodePExpr(sl);
			C_cal("_tsl_settext");
			C_asp(2 * pointer_size + int_size);
		}
		else
		{
			C_loc((arith)(req == R_TSL_SETCOMMA ? ',' : 0));
			PushStringArg(snd, stmp);
			CodePExpr(sl);
			C_cal("_tsl_setdelim");
			C_asp(2 * pointer_size + 2 * int_size);
		}
		FreePtr(stmp);
		break;
	}


	/* Wave 13 builtins & methods */
	case R_STR_EQ:
	case R_STR_NE:
	case R_STR_LT:
	case R_STR_LE:
	case R_STR_GT:
	case R_STR_GE:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		arith atmp = NewPtr(0), btmp = NewPtr(0);

		SaveStringOperand(a, atmp);
		SaveStringOperand(b, btmp);
		PushStringArg(b, btmp);
		PushStringArg(a, atmp);
		C_cal("_pstr_cmp_iso");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lfr(int_size);
		switch (req)
		{
		case R_STR_EQ: C_teq(); break;
		case R_STR_NE: C_tne(); break;
		case R_STR_LT: C_tlt(); break;
		case R_STR_LE: C_tle(); break;
		case R_STR_GT: C_tgt(); break;
		case R_STR_GE: C_tge(); break;
		}
		FreePtr(btmp);
		FreePtr(atmp);
		break;
	}

	case R_COMPAREBYTE:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		struct node *n = arg->nd_right->nd_right->nd_left;
		CodePExpr(n);
		if (BaseType(n->nd_type) == long_type)
			Long2Int();
		CodeDAddress(b);
		CodeDAddress(a);
		C_cal("_pcmpbyte");
		C_asp(2 * pointer_size + int_size);
		C_lfr(int_size);
		break;
	}

	case R_FORMATFLOAT:
	{
		struct node *fnd = arg->nd_left;
		struct node *vnd = arg->nd_right->nd_left;
		arith ftmp = NewPtr(0);
		arith blk = StrResultBlock();

		fp_used = 1;
		SaveStringOperand(fnd, ftmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		CodePExpr(vnd);
		if (BaseType(vnd->nd_type) != real_type)
			Int2Real(vnd->nd_type->tp_size);
		PushStringArg(fnd, ftmp);
		C_cal("_pfmtfloat");
		C_asp(2 * pointer_size + 2 * int_size + real_size);
		FreePtr(ftmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_COMPAREVALUE:
	{
		struct node *a = arg->nd_left;
		struct node *b = arg->nd_right->nd_left;
		int is_real = (BaseType(a->nd_type) == real_type || BaseType(b->nd_type) == real_type);
		label l_lt = ++text_label, l_gt = ++text_label, l_done = ++text_label;
		if (is_real)
		{
			fp_used = 1;
			CodePExpr(a);
			if (BaseType(a->nd_type) != real_type) Int2Real(a->nd_type->tp_size);
			CodePExpr(b);
			if (BaseType(b->nd_type) != real_type) Int2Real(b->nd_type->tp_size);
			C_cmf(real_size);
		}
		else
		{
			CodePExpr(a);
			if (BaseType(a->nd_type) == long_type) Long2Int();
			CodePExpr(b);
			if (BaseType(b->nd_type) == long_type) Long2Int();
			C_cmi(int_size);
		}
		C_dup(int_size);
		C_zlt(l_lt);
		C_zgt(l_gt);
		C_loc((arith) 0);
		C_bra(l_done);
		C_df_ilb(l_lt);
		C_asp(int_size);
		C_loc((arith) -1);
		C_bra(l_done);
		C_df_ilb(l_gt);
		C_loc((arith) 1);
		C_df_ilb(l_done);
		break;
	}

	case R_ISVALIDDATE:
	{
		struct node *y = arg->nd_left;
		struct node *m = arg->nd_right->nd_left;
		struct node *d = arg->nd_right->nd_right->nd_left;
		CodePExpr(d);
		CodePExpr(m);
		CodePExpr(y);
		C_cal("_pisvaliddate");
		C_asp(3 * int_size);
		C_lfr(int_size);
		break;
	}

	case R_EXTDIR:
	case R_EXTPATH:
	case R_EXTNAME:
	case R_EXTEXT:
	{
		arith stmp = NewPtr(0);
		arith blk = StrResultBlock();
		const char *fn = (req == R_EXTDIR) ? "_pextdir"
			: (req == R_EXTPATH) ? "_pextpath"
			: (req == R_EXTNAME) ? "_pextname" : "_pextext";
		SaveStringOperand(left, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		PushStringArg(left, stmp);
		C_cal((char *)fn);
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_CHGEXT:
	{
		struct node *s = arg->nd_left;
		struct node *ext = arg->nd_right->nd_left;
		arith stmp = NewPtr(0), etmp = NewPtr(0);
		arith blk = StrResultBlock();
		SaveStringOperand(s, stmp);
		SaveStringOperand(ext, etmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		PushStringArg(ext, etmp);
		PushStringArg(s, stmp);
		C_cal("_pchgext");
		C_asp(3 * pointer_size + 3 * int_size);
		FreePtr(etmp);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_CONCATPATHS:
	{
		arith blk = StrResultBlock();
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		if (left->nd_class == Xset && IsDynArray(left->nd_type))
		{
			arith slot = TmpSpace(pointer_size, pointer_align);
			arith ltmp = NewPtr(0);
			C_zer(pointer_size);
			C_lal(slot);
			C_sti(pointer_size);
			C_lal(slot);
			CodeAddrToTmp(ltmp);
			CodeDynArrLitToTmp(ltmp, left->nd_type, left);
			FreePtr(ltmp);
			C_lal(slot);
			C_loi(pointer_size);
		}
		else
			CodePExpr(left);
		C_cal("_pconcatpaths");
		C_asp(2 * pointer_size + int_size);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_FILEGETATTR:
	{
		arith stmp = NewPtr(0);
		SaveStringOperand(left, stmp);
		PushStringArg(left, stmp);
		C_cal("_pfilegetattr");
		C_asp(pointer_size + int_size);
		C_lfr(int_size);
		FreePtr(stmp);
		break;
	}

	case R_FINDFIRST:
	{
		struct node *pat = arg->nd_left;
		struct node *attr = arg->nd_right->nd_left;
		struct node *rec = arg->nd_right->nd_right->nd_left;
		arith ptmp = NewPtr(0);
		SaveStringOperand(pat, ptmp);
		CodeDAddress(rec);
		CodePExpr(attr);
		PushStringArg(pat, ptmp);
		C_cal("_pfindfirst");
		C_asp(2 * pointer_size + 2 * int_size);
		C_lfr(int_size);
		FreePtr(ptmp);
		break;
	}

	case R_FINDNEXT:
		CodeDAddress(left);
		C_cal("_pfindnext");
		C_asp(pointer_size);
		C_lfr(int_size);
		break;

	case R_FINDCLOSE:
		CodeDAddress(left);
		C_cal("_pfindclose");
		C_asp(pointer_size);
		break;

	case R_TSL_ADDDELIM:
	{
		struct node *sl = arg->nd_left;
		struct node *snd = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);
		SaveStringOperand(snd, stmp);
		PushStringArg(snd, stmp);
		CodePExpr(sl);
		C_cal("_tsl_adddelim");
		C_asp(2 * pointer_size + int_size);
		FreePtr(stmp);
		break;
	}

	case R_TSL_ADDSTRINGS:
	{
		struct node *sl = arg->nd_left;
		struct node *arr = arg->nd_right->nd_left;
		if (arr->nd_class == Xset && IsDynArray(arr->nd_type))
		{
			arith slot = TmpSpace(pointer_size, pointer_align);
			arith ltmp = NewPtr(0);
			C_zer(pointer_size);
			C_lal(slot);
			C_sti(pointer_size);
			C_lal(slot);
			CodeAddrToTmp(ltmp);
			CodeDynArrLitToTmp(ltmp, arr->nd_type, arr);
			FreePtr(ltmp);
			C_lal(slot);
			C_loi(pointer_size);
		}
		else
			CodePExpr(arr);
		CodePExpr(sl);
		C_cal("_tsl_addarr");
		C_asp(2 * pointer_size);
		break;
	}

	case R_TSL_CSORT:
	{
		struct node *sl = arg->nd_left;
		struct node *cmp = arg->nd_right->nd_left;
		if (cmp->nd_class == NameOrCall && cmp->nd_left && cmp->nd_left->nd_class == Def
		    && (cmp->nd_left->nd_def->df_kind & D_ROUTINE))
			C_lpi(cmp->nd_left->nd_def->prc_name);
		else if (cmp->nd_type && (cmp->nd_type->tp_fund & T_ROUTINE))
		{
			arith ptmp = NewPtr(0);
			CodePExpr(cmp);
			CodeAddrToTmp(ptmp);
			C_asp(pointer_size); /* drop static link */
			CodeAddrFromTmp(ptmp);
			FreePtr(ptmp);
		}
		else
			CodePExpr(cmp);
		CodePExpr(sl);
		C_cal("_tsl_csort");
		C_asp(2 * pointer_size);
		break;
	}

	case R_TSL_TOARR:
		CodePExpr(left);
		C_cal("_tsl_toarr");
		C_asp(pointer_size);
		C_lfr(pointer_size);
		break;

	case R_TSL_INSERT:
	{
		struct node *sl = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *snd = arg->nd_right->nd_right->nd_left;
		arith stmp = NewPtr(0);
		SaveStringOperand(snd, stmp);
		PushStringArg(snd, stmp);
		CodePExpr(ind);
		CodePExpr(sl);
		C_cal("_tsl_insert");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		break;
	}

	case R_TSL_EXCH:
	{
		struct node *sl = arg->nd_left;
		struct node *i1 = arg->nd_right->nd_left;
		struct node *i2 = arg->nd_right->nd_right->nd_left;
		CodePExpr(i2);
		CodePExpr(i1);
		CodePExpr(sl);
		C_cal("_tsl_exch");
		C_asp(pointer_size + 2 * int_size);
		break;
	}

	case R_TLST_CREATE:
		C_cal("_tlst_create");
		C_lfr(pointer_size);
		break;

	case R_TLST_FREE:
	case R_TLST_CLEAR:
		CodePExpr(left);
		C_cal(req == R_TLST_FREE ? "_tlst_free" : "_tlst_clear");
		C_asp(pointer_size);
		break;

	case R_TLST_ADD:
	case R_TLST_INDEXOF:
	{
		struct node *lst = arg->nd_left;
		struct node *item = arg->nd_right->nd_left;
		CodePExpr(item);
		if (item->nd_type->tp_size != pointer_size)
		{
			C_loc(item->nd_type->tp_size);
			C_loc(pointer_size);
			C_cii();
		}
		CodePExpr(lst);
		C_cal(req == R_TLST_ADD ? "_tlst_add" : "_tlst_indexof");
		C_asp(2 * pointer_size);
		C_lfr(int_size);
		break;
	}

	case R_TLST_INSERT:
	{
		struct node *lst = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *item = arg->nd_right->nd_right->nd_left;
		CodePExpr(item);
		if (item->nd_type->tp_size != pointer_size)
		{
			C_loc(item->nd_type->tp_size);
			C_loc(pointer_size);
			C_cii();
		}
		CodePExpr(ind);
		CodePExpr(lst);
		C_cal("_tlst_insert");
		C_asp(2 * pointer_size + int_size);
		break;
	}

	case R_TLST_DELETE:
	{
		struct node *lst = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		CodePExpr(ind);
		CodePExpr(lst);
		C_cal("_tlst_delete");
		C_asp(pointer_size + int_size);
		break;
	}

	case R_TLST_EXCH:
	{
		struct node *lst = arg->nd_left;
		struct node *i1 = arg->nd_right->nd_left;
		struct node *i2 = arg->nd_right->nd_right->nd_left;
		CodePExpr(i2);
		CodePExpr(i1);
		CodePExpr(lst);
		C_cal("_tlst_exch");
		C_asp(pointer_size + 2 * int_size);
		break;
	}

	case R_TLST_FIRST:
	case R_TLST_LAST:
		CodePExpr(left);
		C_cal(req == R_TLST_FIRST ? "_tlst_first" : "_tlst_last");
		C_asp(pointer_size);
		C_lfr(pointer_size);
		break;

	case R_TLST_GET:
	{
		struct node *lst = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		CodePExpr(ind);
		CodePExpr(lst);
		C_cal("_tlst_get");
		C_asp(pointer_size + int_size);
		C_lfr(pointer_size);
		break;
	}

	case R_TLST_SET:
	{
		struct node *lst = arg->nd_left;
		struct node *ind = arg->nd_right->nd_left;
		struct node *item = arg->nd_right->nd_right->nd_left;
		CodePExpr(item);
		if (item->nd_type->tp_size != pointer_size)
		{
			C_loc(item->nd_type->tp_size);
			C_loc(pointer_size);
			C_cii();
		}
		CodePExpr(ind);
		CodePExpr(lst);
		C_cal("_tlst_set");
		C_asp(2 * pointer_size + int_size);
		break;
	}

	case R_STR_SPLIT:
	{
		struct node *s = arg->nd_left;
		struct node *seps = arg->nd_right->nd_left;
		struct node *opts = arg->nd_right->nd_right ? arg->nd_right->nd_right->nd_left : NULLNODE;
		arith stmp = NewPtr(0), septmp = NewPtr(0);
		SaveStringOperand(s, stmp);
		SaveStringOperand(seps, septmp);
		if (opts)
			CodePExpr(opts);
		else
			C_loc((arith) 0);
		PushStringArg(seps, septmp);
		PushStringArg(s, stmp);
		C_cal("_pstr_split");
		C_asp(2 * pointer_size + 3 * int_size);
		C_lfr(pointer_size);
		FreePtr(septmp);
		FreePtr(stmp);
		break;
	}

	case R_STR_JOIN:
	{
		struct node *sep = arg->nd_left;
		struct node *arr = arg->nd_right->nd_left;
		arith stmp = NewPtr(0);
		arith blk = StrResultBlock();
		SaveStringOperand(sep, stmp);
		C_loc(TurboStringCap(turbo_string255_type));
		C_lae_dlb(blk, (arith) 0);
		if (arr->nd_class == Xset && IsDynArray(arr->nd_type))
		{
			arith slot = TmpSpace(pointer_size, pointer_align);
			arith ltmp = NewPtr(0);
			C_zer(pointer_size);
			C_lal(slot);
			C_sti(pointer_size);
			C_lal(slot);
			CodeAddrToTmp(ltmp);
			CodeDynArrLitToTmp(ltmp, arr->nd_type, arr);
			FreePtr(ltmp);
			C_lal(slot);
			C_loi(pointer_size);
		}
		else
			CodePExpr(arr);
		PushStringArg(sep, stmp);
		C_cal("_pstr_join");
		C_asp(3 * pointer_size + 2 * int_size);
		FreePtr(stmp);
		C_lae_dlb(blk, (arith) 0);
		break;
	}

	case R_MAXVALUE:
	case R_MINVALUE:
	case R_SUMOFSQUARES:
	{
		struct type *atp = left->nd_type;
		int is_real = (req == R_SUMOFSQUARES);
		const char *fn;
		if (atp->tp_fund == T_POINTER)
		{
			struct node *cnt = arg->nd_right->nd_left;
			if (PointedtoType(atp) == real_type)
				is_real = 1;
			CodePExpr(cnt);
			if (BaseType(cnt->nd_type) == long_type)
				Long2Int();
			CodePExpr(left);
		}
		else if (IsDynArray(atp))
		{
			arith ptmp = NewPtr(0);
			if (BaseType(atp->arr_elem) == real_type)
				is_real = 1;
			CodePExpr(left);
			CodeAddrToTmp(ptmp);
			CodeAddrFromTmp(ptmp);
			C_cal("_dalen");
			C_asp(pointer_size);
			C_lfr(int_size);
			CodeAddrFromTmp(ptmp);
			FreePtr(ptmp);
		}
		else
		{
			arith lo = 0, hi = 0;
			if (BaseType(atp->arr_elem) == real_type)
				is_real = 1;
			getbounds(IndexType(atp), &lo, &hi);
			C_loc(hi - lo + 1);
			CodeDAddress(left);
		}
		if (is_real)
		{
			fp_used = 1;
			fn = (req == R_MAXVALUE) ? "_pmaxval_r"
				: (req == R_MINVALUE) ? "_pminval_r" : "_psumsq_r";
			C_cal((char *)fn);
			C_asp(pointer_size + int_size);
			C_lfr(real_size);
		}
		else
		{
			fn = (req == R_MAXVALUE) ? "_pmaxval_i" : "_pminval_i";
			C_cal((char *)fn);
			C_asp(pointer_size + int_size);
			C_lfr(int_size);
		}
		break;
	}

	case R_HALT:
		if (left)
			CodePExpr(left);
		else
			C_zer(int_size);
		C_cal(HaltName()); /* can't return */
		C_asp(int_size); /* help the optimizer(s) */
		break;

	default:
		crash("(CodeStd)");
		UNREACHABLE_CODE;
	}
}

void Long2Int(void)
{
	/* convert a long to integer */

	if (int_size == long_size)
		return;

	C_loc(long_size);
	C_loc(int_size);
	C_cii();
}

void Int2Long(void)
{
	/* convert integer to long */

	if (int_size == long_size)
		return;
	C_loc(int_size);
	C_loc(long_size);
	C_cii();
}

void Int2Real(arith size)
/* size is different for integers and longs */
{
	/* convert integer to real */
	C_loc(size);
	C_loc(real_size);
	C_cif();
}

void Real2Int(void)
{
	/* convert real to integer */
	C_loc(real_size);
	C_loc(int_size);
	C_cfi();
}

void RangeCheck(struct type *tpl, struct type *tpr)
{
	/*	Generate a range check if neccessary
	 */

	arith llo, lhi, rlo, rhi;

	if (bounded(tpl))
	{
		/* in this case we might need a range check */
		if (!bounded(tpr))
			/* yes, we need one */
			genrck(tpl);
		else
		{
			/* both types are restricted. check the bounds to see
			 whether we need a range check.  We don't need one
			 if the range of values of the right hand side is a
			 subset of the range of values of the left hand side.
			 */
			getbounds(tpl, &llo, &lhi);
			getbounds(tpr, &rlo, &rhi);
			if (llo > rlo || lhi < rhi)
				genrck(tpl);
		}
	}
}

static void genrck(struct type *tp)
{
	/*	Generate a range check descriptor for type "tp" when
	 necessary. Return its label.
	 */

	arith lb, ub;
	label o1;
	int newlabel = 0;

	if (options['R'])
		return;

	getbounds(tp, &lb, &ub);

	if (tp->tp_fund == T_SUBRANGE)
	{
		if (!(o1 = tp->sub_rck))
		{
			tp->sub_rck = o1 = ++data_label;
			newlabel = 1;
		}
	}
	else if (!(o1 = tp->enm_rck))
	{
		tp->enm_rck = o1 = ++data_label;
		newlabel = 1;
	}
	if (newlabel)
	{
		C_df_dlb(o1);
		C_rom_cst(lb);
		C_rom_cst(ub);
	}
	C_lae_dlb(o1, (arith) 0);
	C_rck(word_size);
}

void CodePExpr(struct node *nd)
{
	/*	Generate code to push the value of the expression "nd"
	 on the stack.
	 */

	struct desig designator;
	struct type *tp = BaseType(nd->nd_type);

	designator = InitDesig;
	CodeExpr(nd, &designator, NO_LABEL );
	if ((tp->tp_fund & (T_ARRAY | T_RECORD)) && !IsDynArray(tp))
	{
		/* A composite value is on the stack as its address already
		 * when the expression produced it (a Turbo Pascal string
		 * concatenation, for instance). */
		if (designator.dsg_kind != DSG_LOADED)
			CodeAddress(&designator);
	}
	else
		CodeValue(&designator, nd->nd_type);
}

void CodeDAddress(struct node *nd)
{
	/*	Generate code to push the address of the designator "nd"
	 on the stack.
	 */

	struct desig designator;

	designator = InitDesig;
	CodeDesig(nd, &designator);
	CodeAddress(&designator);
}

void CodeDStore(struct node *nd)
{
	/*	Generate code to store the expression on the stack
	 into the designator "nd".
	 */

	struct desig designator;

	designator = InitDesig;
	CodeDesig(nd, &designator);
	CodeStore(&designator, nd->nd_type);
}

static void RegisterMessages(struct def *df)
{
	struct type *tp;

	for (; df; df = df->df_nextinscope)
	{
		if (df->df_kind == D_VARIABLE && !(df->df_flags & D_NOREG))
		{
			/* Examine type and size
			 */
			tp = BaseType(df->df_type);
			if (df->df_flags & D_VARPAR || tp->tp_fund & T_POINTER)
				C_ms_reg(df->var_off, pointer_size, reg_pointer, 0);

			else if (df->df_flags & D_LOOPVAR)
				C_ms_reg(df->var_off, tp->tp_size, reg_loop, 2);
			else if (tp->tp_fund & T_NUMERIC)
				C_ms_reg(df->var_off, tp->tp_size,
						tp->tp_fund == T_REAL ? reg_float : reg_any, 0);
		}
	}
}

int ChkForInStat(struct node *var, struct node *cont)
{
	struct type *ctp, *etp;
	struct def *df;
	int ok;

	ok = ChkVariable(var);
	if (!options['s'] && cont->nd_class == Name)
	{
		struct scopelist *scl = CurrVis;
		struct def *tdf = 0;
		while (scl)
		{
			if ((tdf = lookup(cont->nd_IDF, scl->sc_scope, D_INUSE)))
				break;
			scl = nextvisible(scl);
		}
		if (tdf && (tdf->df_kind & (D_TYPE | D_FTYPE))
		    && tdf->df_type
		    && ((BaseType(tdf->df_type)->tp_fund & T_ORDINAL)
		        || (tdf->df_type->tp_fund == T_ARRAY && !IsDynArray(tdf->df_type)
		            && !IsConformantArray(tdf->df_type) && !IsTurboString(tdf->df_type))))
		{
			cont->nd_class = Def;
			cont->nd_def = tdf;
			cont->nd_type = (tdf->df_type->tp_fund == T_ARRAY)
				? IndexType(tdf->df_type) : tdf->df_type;
		}
		else
		{
			ok &= ChkExpression(cont);
			MarkUsed(cont);
		}
	}
	else
	{
		ok &= ChkExpression(cont);
		MarkUsed(cont);
	}
	if (!ok)
		return 0;

	if (var->nd_class != Def || !(df = var->nd_def) || df->df_kind != D_VARIABLE)
	{
		node_error(var, "for..in: control variable expected");
		return 0;
	}
	if (df->df_flags & D_INLOOP)
	{
		node_error(var, "for..in: control variable already used");
		return 0;
	}
	if (df->df_flags & D_CONSTPAR)
	{
		node_error(var, "for..in: control variable is a const parameter");
		return 0;
	}

	ctp = BaseType(cont->nd_type);
	if (cont->nd_class == Def && cont->nd_def && (cont->nd_def->df_kind & (D_TYPE | D_FTYPE))
	    && (ctp->tp_fund & T_ORDINAL))
		etp = cont->nd_type;
	else if (IsTurboString(ctp) || ctp->tp_fund == T_STRINGCONST)
		etp = char_type;
	else if (IsDynArray(ctp) || (ctp->tp_fund == T_ARRAY && !IsConformantArray(ctp)))
		etp = ctp->arr_elem;
	else if (ctp->tp_fund == T_SET)
		etp = (ctp == emptyset_type) ? var->nd_type : ElementType(ctp);
	else if (tstringlist_type && ctp == tstringlist_type)
		etp = turbo_string255_type;
	else
	{
		node_error(cont, "for..in: array, string, or set expected");
		return 0;
	}

	if (!TstAssCompat(var->nd_type, etp))
	{
		/* Allow structural compatibility for 2D arrays: e.g.
		 * for tab in Examples do (array[1..2] of string vs array[1..16, 1..2] of string)
		 */
		struct type *vtp = BaseType(var->nd_type);
		struct type *betp = BaseType(etp);
		int struct_ok = 0;
		if (!options['s'] && vtp->tp_fund == T_ARRAY && betp->tp_fund == T_ARRAY
		    && !IsTurboString(vtp) && !IsTurboString(betp)
		    && !IsDynArray(vtp) && !IsDynArray(betp)
		    && !IsConformantArray(vtp) && !IsConformantArray(betp)
		    && vtp->tp_size == betp->tp_size
		    && TstAssCompat(vtp->arr_elem, betp->arr_elem))
			struct_ok = 1;
		if (!struct_ok)
		{
			node_error(var, "for..in: incompatible element type");
			return 0;
		}
	}

	MarkDef(var, (unsigned short)(D_INLOOP | D_SET | D_USED), 1);
	return 1;
}

void CodeBeginForIn(struct forinstate *st, struct node *var, struct node *cont)
{
	struct type *ctp = BaseType(cont->nd_type);
	struct type *etp;
	struct type *vtp = var->nd_type;
	arith elsz = 1;
	int packed = 0;

	st->fi_var = var;
	st->fi_cont = cont;
	st->fi_idx = NewInt(0);
	st->fi_hi = NewInt(0);
	st->fi_ptr = 0;
	st->fi_settmp = 0;
	st->fi_setsz = 0;
	st->fi_top = ++text_label;
	st->fi_next = ++text_label;
	st->fi_exit = ++text_label;
	st->fi_isset = 0;
	st->fi_ok = 1;

	if (cont->nd_class == Def && cont->nd_def && (cont->nd_def->df_kind & (D_TYPE | D_FTYPE))
	    && (ctp->tp_fund & T_ORDINAL))
	{
		arith lo = 0, hi = 0;
		getbounds(cont->nd_type, &lo, &hi);
		C_loc(lo);
		C_stl(st->fi_idx);
		C_loc(hi);
		C_stl(st->fi_hi);
		C_df_ilb(st->fi_top);
		C_lol(st->fi_idx);
		C_lol(st->fi_hi);
		C_bgt(st->fi_exit);
		C_lol(st->fi_idx);
		RangeCheck(vtp, cont->nd_type);
		CodeDStore(var);
		return;
	}

	if (ctp->tp_fund == T_SET)
	{
		arith lo = 0, hi = 0;
		st->fi_isset = 1;
		if (ctp == emptyset_type)
		{
			C_bra(st->fi_exit);
			C_df_ilb(st->fi_top);
			return;
		}
		etp = BaseType(ElementType(ctp));
		if (etp == int_type)
		{
			lo = 0;
			hi = max_intset;
		}
		else
			getbounds(etp, &lo, &hi);
		st->fi_setsz = ctp->tp_size;
		st->fi_settmp = TmpSpace(st->fi_setsz, word_align);
		CodePExpr(cont);
		C_lal(st->fi_settmp);
		C_sti(st->fi_setsz);
		C_loc(lo);
		C_stl(st->fi_idx);
		C_loc(hi);
		C_stl(st->fi_hi);

		C_df_ilb(st->fi_top);
		C_lol(st->fi_idx);
		C_lol(st->fi_hi);
		C_bgt(st->fi_exit);

		C_lal(st->fi_settmp);
		C_loi(st->fi_setsz);
		C_lol(st->fi_idx);
		C_inn(st->fi_setsz);
		C_zeq(st->fi_next);

		C_lol(st->fi_idx);
		RangeCheck(vtp, ElementType(ctp));
		CodeDStore(var);
		return;
	}

	if (tstringlist_type && ctp == tstringlist_type)
	{
		st->fi_ptr = NewPtr(0);
		CodePExpr(cont);
		CodeAddrToTmp(st->fi_ptr);
		/* count is at offset 0 of struct p_tsl */
		CodeAddrFromTmp(st->fi_ptr);
		C_loi(int_size);
		C_dec();
		C_stl(st->fi_hi);
		C_loc((arith) 0);
		C_stl(st->fi_idx);

		C_df_ilb(st->fi_top);
		C_lol(st->fi_idx);
		C_lol(st->fi_hi);
		C_bgt(st->fi_exit);

		C_lol(st->fi_idx);
		CodeAddrFromTmp(st->fi_ptr);
		C_loc(TurboStringCap(vtp));
		CodeDAddress(var);
		C_cal("_tsl_get");
		C_asp(2 * pointer_size + 2 * int_size);
		return;
	}

	st->fi_ptr = NewPtr(0);

	if (IsTurboString(ctp))
	{
		etp = char_type;
		elsz = 1;
		packed = 1;
		CodePExpr(cont);
		CodeAddrToTmp(st->fi_ptr);
		CodeAddrFromTmp(st->fi_ptr);
		C_loi((arith) 1);
		C_stl(st->fi_hi);
		C_loc((arith) 1);
		C_stl(st->fi_idx);
	}
	else if (ctp->tp_fund == T_STRINGCONST)
	{
		etp = char_type;
		elsz = 1;
		packed = 1;
		CodePExpr(cont);
		CodeAddrToTmp(st->fi_ptr);
		C_loc(cont->nd_SLE - 1);
		C_stl(st->fi_hi);
		C_loc((arith) 0);
		C_stl(st->fi_idx);
	}
	else if (IsDynArray(ctp))
	{
		etp = ctp->arr_elem;
		elsz = ctp->arr_elsize;
		packed = 0;
		CodePExpr(cont);
		CodeAddrToTmp(st->fi_ptr);
		CodeAddrFromTmp(st->fi_ptr);
		C_cal("_dalen");
		C_asp(pointer_size);
		C_lfr(int_size);
		C_dec();
		C_stl(st->fi_hi);
		C_loc((arith) 0);
		C_stl(st->fi_idx);
	}
	else
	{
		arith lo, hi;
		etp = ctp->arr_elem;
		elsz = ctp->arr_elsize;
		packed = IsPacked(ctp);
		getbounds(IndexType(ctp), &lo, &hi);
		CodePExpr(cont);
		CodeAddrToTmp(st->fi_ptr);
		C_loc(hi - lo);
		C_stl(st->fi_hi);
		C_loc((arith) 0);
		C_stl(st->fi_idx);
	}

	C_df_ilb(st->fi_top);
	C_lol(st->fi_idx);
	C_lol(st->fi_hi);
	C_bgt(st->fi_exit);

	/* Compute element address: fi_ptr + fi_idx * elsz */
	CodeAddrFromTmp(st->fi_ptr);
	C_lol(st->fi_idx);
	if (int_size != pointer_size)
	{
		C_loc(int_size);
		C_loc(pointer_size);
		C_cii();
	}
	if (elsz != 1)
	{
		C_loc(elsz);
		if (word_size != pointer_size)
		{
			C_loc(word_size);
			C_loc(pointer_size);
			C_cii();
		}
		C_mli(pointer_size);
	}
	C_ads(pointer_size);

	if (IsTurboString(vtp))
	{
		arith etmp = NewPtr(0);
		CodeAddrToTmp(etmp);
		CodeAddrFromTmp(etmp);
		C_loi((arith) 1);
		CodeAddrFromTmp(etmp);
		C_adp((arith) 1);
		C_loc(TurboStringCap(vtp));
		CodeDAddress(var);
		C_cal("_tasc");
		C_asp(2 * pointer_size + 2 * int_size);
		FreePtr(etmp);
	}
	else
	{
		struct desig dsr = InitDesig;
		dsr.dsg_kind = DSG_PLOADED;
		dsr.dsg_offset = 0;
		dsr.dsg_packed = packed;
		if ((etp->tp_fund & (T_ARRAY | T_RECORD)) && !IsDynArray(etp))
			CodeMove(&dsr, var, etp);
		else
		{
			CodeValue(&dsr, etp);
			if (vtp == real_type && BaseType(etp) == int_type)
				Int2Real(etp->tp_size);
			RangeCheck(vtp, etp);
			CodeDStore(var);
		}
	}
}

void CodeEndForIn(struct forinstate *st)
{
	if (st->fi_isset)
		C_df_ilb(st->fi_next);
	C_lol(st->fi_idx);
	C_inc();
	C_stl(st->fi_idx);
	C_bra(st->fi_top);
	C_df_ilb(st->fi_exit);
	FreeInt(st->fi_idx);
	FreeInt(st->fi_hi);
	if (st->fi_ptr)
		FreePtr(st->fi_ptr);
}

void EndForInStat(struct node *var)
{
	if (var && var->nd_class == Def && var->nd_def && var->nd_def->df_kind == D_VARIABLE)
		MarkDef(var, (unsigned short) D_INLOOP, 0);
}

/* Native EM _gto-based try..except / try..finally & raise codegen */
void CodeTryBegin(struct trystate *ts)
{
	ts->ts_spoff = 0;
	ts->ts_rethrow = 0;
	ts->ts_handler = ++text_label;
	ts->ts_end = ++text_label;
	ts->ts_descr = ++data_label;
	ts->ts_isfinally = 0;
	if (!err_occurred)
	{
		ts->ts_spoff = TmpSpace(pointer_size, pointer_align);
		ts->ts_rethrow = NewInt(0);
		C_ms_gto();
		C_df_dlb(ts->ts_descr);
		C_rom_ilb(ts->ts_handler);
		C_rom_cst(ts->ts_spoff);
		C_loc((arith) 0);
		C_stl(ts->ts_rethrow);
		C_lor((arith) 1);
		CodeAddrToTmp(ts->ts_spoff);
		C_lae_dlb(ts->ts_descr, (arith) 0);
		if (proclevel == 0 && options['T'])
		{
			/* -T: the main program's LB for _gto, stored where it
			 * is first needed (progs.c, call_ini) */
			C_lxl((arith) 0);
			if (pointer_size == word_size)
				C_ste_dnam("_m_lb", (arith) 0);
			else
				C_sde_dnam("_m_lb", (arith) 0);
		}
		if (proclevel == 0)
			C_zer(pointer_size);
		else
			C_lor((arith) 0);
		C_cal("_pexc_push");
		C_asp(2 * pointer_size);
	}
}

void CodeTryExcept(struct trystate *ts)
{
	ts->ts_isfinally = 0;
	if (!err_occurred)
	{
		C_cal("_pexc_pop");
		C_bra(ts->ts_end);
		C_df_ilb(ts->ts_handler);
	}
}

void CodeTryFinally(struct trystate *ts)
{
	ts->ts_isfinally = 1;
	if (!err_occurred)
	{
		label l_run = ++text_label;
		C_cal("_pexc_pop");
		C_bra(l_run);
		C_df_ilb(ts->ts_handler);
		C_loc((arith) 1);
		C_stl(ts->ts_rethrow);
		C_df_ilb(l_run);
	}
}

void CodeTryEnd(struct trystate *ts)
{
	if (!err_occurred)
	{
		if (ts->ts_isfinally)
		{
			C_lol(ts->ts_rethrow);
			C_zeq(ts->ts_end);
			C_cal("_pexc_reraise");
		}
		C_df_ilb(ts->ts_end);
	}
	if (ts->ts_rethrow)
		FreeInt(ts->ts_rethrow);
}

void CodeRaise(struct node *expp)
{
	if (expp)
	{
		if (!ChkExpression(expp))
			return;
		MarkUsed(expp);
		if (!err_occurred)
		{
			if (expp->nd_type == exception_type || expp->nd_type->tp_fund == T_POINTER)
			{
				CodePExpr(expp);
				C_cal("_pexc_raise");
				C_asp(pointer_size);
			}
			else
				C_cal("_pexc_reraise");
		}
	}
	else if (!err_occurred)
		C_cal("_pexc_reraise");
}
