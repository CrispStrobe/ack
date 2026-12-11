/*
 * i51 back end: compact EM to 8051 assembly (I51-PLAN M3.3, first stage).
 *
 *   be < module.m > module.s
 *
 * Each EM instruction becomes a short inline sequence or a call into
 * mach/i51/libem, with the semantics util/emvm implements; see
 * mach/i51/README for the ABI. Conventions of the generated code:
 *
 *   DPTR     carries the instruction's 16-bit operand (constant, frame
 *            offset, size, or address) into the runtime routine;
 *   A        holds a comparison result after .tst / .cmpw (0, 1, 0xFF),
 *            which conditional branches test inline;
 *   frame    locals at LB-n, argument n at LB+4+n (LB points at a 4-byte
 *            header: saved LB, saved hardware SP), so an EM offset n
 *            becomes n < 0 ? n : n + 4.
 *
 * Names: EM `name` is `_name` in assembly, as on the other ACK back ends;
 * numeric data labels are .D<n>, instruction labels .I<proc>_<n>.
 */

#include <em_mes.h>
#define MS_ASM ms_asm /* inline assembly (asm_block) */
#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <stdarg.h>
#include "em_pseu.h"
#include "em_mnem.h"
#include "em_spec.h"
#include "em_flag.h"
#include "em_ptyp.h"
#include "em_comp.h"

extern char em_mnem[][4];
extern char em_flag[];

static int procno;      /* current procedure, for unique labels */
static int ovl_second;  /* emitting a frame variant after its static one (ovl.h) */
static int ovl_units;   /* .OU<n>: units of led's call graph (ovl.h) */
static int sect = -1;   /* current section: 0 text, 1 data, 2 bss */
static int hasnloc;     /* the current pro gave its locals size */
static char pending[4096]; /* data labels waiting for their section */

static void section(int s);

/* A procedure's assembly is buffered for the peephole pass. Keep the
 * destination explicit: ISO C does not make stdout an assignable pointer,
 * and open_memstream is not available on every compiler host. */
struct output_buffer {
	char* data;
	size_t length, capacity;
};
static struct output_buffer* capture_output;
static void emitf(const char* format, ...)
#if defined(__GNUC__)
	__attribute__((format(printf, 1, 2)))
#endif
;

/* EM defines a data label before the con/rom/bss that decides whether it
 * lives in .data or .bss, so labels are held until then.
 *
 * Constants in code memory (I51-PLAN M3.7): data whose label ends in
 * "__code" (<i51code.h>'s CODE_TABLE) goes into .text, and so do the
 * items that follow it up to the next label. It stays in flash, is not
 * copied to xdata, and must be read with code_read8/16 (MOVC). */
static int incode; /* the current data object lives in code memory */

/*
 * The code window (-c, I51-PLAN M3.7; mach/i51/README, sections 2 and 9):
 * EM addresses 0x8000..0xFF7F name code memory, address 0x8000 + c the
 * code byte at c. A data object that is wholly `rom` and has only
 * numeric labels (string literals, floating constants, case tables,
 * descriptors) goes into .rom, which the platform keeps in flash after
 * the code; references to it add 0x8000. Loads through a pointer that
 * may lie in the window go through the runtime (.cwin, .cwchk), loads
 * from a known window address are MOVC. Objects named by a store or gto
 * stay in xdata, and so does everything with a named label, which other
 * files may reference without the offset.
 */
#define CODEWIN 0x8000L
static int codewin;            /* -c: the window is on */
static unsigned char* romdlb;  /* per numeric label: 1 it lives in .rom */
static long nromdlb;
static long pending_dlb = -1;  /* the first pending label, -1 if named */
static int pending_named;      /* a pending label is a name */
static int inrom;              /* the current data object lives in .rom */

static int is_rom_dlb(long d)
{
	return codewin && d >= 0 && d < nromdlb && romdlb[d] == 1;
}

/* The text after ".D<n>" that makes a reference a window address. */
static const char* dlb_bias(long d)
{
	return is_rom_dlb(d) ? "+32768" : "";
}

/* The prefix of a data name: "_" for EM's, none for the static frames
 * of ovl.h (".Ox_<proc>", ".Oi_<proc>"). */
static const char* dpfx(const char* s)
{
	return s[0] == '.' ? "" : "_";
}

/* Variables in internal RAM: see idata_scan. */
#define IDATA_AUTO 24
#define IDBYTE ((arith)1 << 30) /* in em_off: a 1-byte loe / ste (arith may be 32 bits) */
static int no_auto_idata;       /* -x */
static unsigned char* iddlb;    /* per numeric label: 1 it lives in idata */
static long niddlb;
static char** idnames;          /* the named labels that live in idata */
static size_t nidnames;
static int inidata;             /* the current data object lives in idata */
static arith inidata_space;     /* its .ibss size, -1: as declared */
static arith* idspace;          /* the .ibss size of lone bss objects ... */
static size_t* idspace_lab;     /* ... by the body index of their first label */
static size_t nidspace;
static size_t pending_lab = (size_t)-1; /* body index of the first pending label */
static int pending_idata;       /* the pending labels live in idata */

/* An object whose .ibss size is what the file accesses: not exported. */
#define ID_SHRINK(b) ((b)->isbss && (b)->nbss == 1 && !((b)->bad & 2))

struct idobj {
	size_t lab, endlab;   /* body[lab .. endlab-1]: its labels */
	size_t end;           /* body[endlab .. end-1]: its data, up to the next label */
	arith size, extent;   /* declared size; bytes accessed */
	int refs, bad, isdata, isbss, nbss, explicit_;
};

static int idata_suffix(const char* s)
{
	size_t n = strlen(s);
	return n > 7 && !strcmp(s + n - 7, "__idata");
}

static int idata_name(const char* s)
{
	size_t i;
	for (i = 0; i < nidnames; i++)
		if (!strcmp(idnames[i], s))
			return 1;
	return 0;
}

/* Whether the data label of p lives in idata. */
static int is_idata(struct e_instr* p)
{
	if (p->em_argtype == sof_ptyp && !strncmp(p->em_dnam, ".Oi_", 4))
		return 1; /* a byte local of a static variant (ovl.h) */
	if (p->em_argtype == nof_ptyp)
		return p->em_dlb >= 0 && p->em_dlb < niddlb && iddlb[p->em_dlb];
	if (p->em_argtype == sof_ptyp)
		return idata_suffix(p->em_dnam) || idata_name(p->em_dnam);
	return 0;
}

/* The direct address of byte i of p's operand. */
static const char* idata_addr(struct e_instr* p, int i)
{
	static char buf[4][160];
	static int j;
	long off = (long)(p->em_off & 0xffff) + i;
	j = (j + 1) & 3;
	if (p->em_argtype == sof_ptyp && !strncmp(p->em_dnam, ".Oi_", 4))
		snprintf(buf[j], sizeof(buf[j]), "0x%03lx", 0x700 + off); /* OVL_FAKE (ovl.h) */
	else if (p->em_argtype == nof_ptyp)
		snprintf(buf[j], sizeof(buf[j]), ".D%ld+%ld", (long)p->em_dlb, off);
	else
		snprintf(buf[j], sizeof(buf[j]), "%s%s+%ld", dpfx(p->em_dnam), p->em_dnam, off);
	return buf[j];
}

/*
 * Read-only data in code memory (every platform; rodata_scan). A data
 * object no other file can name, whose every reference this file makes
 * is a load be emits as MOVC -- loe, lde, "lae; loi 1/2/4" (rewritten to
 * loe/lde), an indexed loi, the source of a blm or the buffer of write --
 * goes into .rom at its plain code address: nothing can write it or hold
 * its address, so its `con` or `rom` values need no copy in xdata.
 */
#define BLMCODE ((arith)1 << 29) /* in a blm's em_cst: the source is rodata */
#define ROLOAD ((arith)0x7ec0de01) /* in a loi's em_off: of rodata, indexed */
static unsigned char* rodlb;    /* per numeric label: 1 it is rodata */
static long nrodlb;
static char** ronames;          /* the named labels that are rodata */
static size_t nronames;
static int pending_rodata;      /* the pending labels are rodata */

static int rodata_name(const char* s)
{
	size_t i;
	for (i = 0; i < nronames; i++)
		if (!strcmp(ronames[i], s))
			return 1;
	return 0;
}

/* Whether the data label of p is rodata (read with MOVC). */
static int is_rodata(struct e_instr* p)
{
	if (p->em_argtype == nof_ptyp)
		return p->em_dlb >= 0 && p->em_dlb < nrodlb && rodlb[p->em_dlb];
	if (p->em_argtype == sof_ptyp)
		return nronames && rodata_name(p->em_dnam);
	return 0;
}

/* Whether the data label p defines (EM_DEFDLB, EM_DEFDNAM) is rodata. */
static int rodata_def(struct e_instr* p)
{
	if (p->em_type == EM_DEFDLB)
		return p->em_dlb >= 0 && p->em_dlb < nrodlb && rodlb[p->em_dlb];
	return p->em_type == EM_DEFDNAM && nronames && rodata_name(p->em_dnam);
}

static int idata_byte(struct e_instr* p)
{
	return (p->em_off & IDBYTE) != 0;
}

/* Whether p is a loi of 1 or 2 bytes at an indexed rodata address. */
static int ro_loi(struct e_instr* p)
{
	return p->em_type == EM_MNEM && p->em_opcode == op_loi && p->em_argtype == cst_ptyp
	    && p->em_off == ROLOAD;
}

/* A word (or a marked byte) of rodata into the registers lo, hi: MOVC. */
static void ro_load16(struct e_instr* p, const char* lo, const char* hi)
{
	emitf("\tmov dptr,#%s\n\tclr a\n\tmovc a,@a+dptr\n\tmov %s,a\n", idata_addr(p, 0), lo);
	if (idata_byte(p))
		emitf("\tmov %s,#0\n", hi);
	else
		emitf("\tmov a,#1\n\tmovc a,@a+dptr\n\tmov %s,a\n", hi);
}

static int skiplab; /* local labels .S<n> */

/* ine, dee, zre of an idata word: inline. */
static void idata_rmw(struct e_instr* p)
{
	const char *lo = idata_addr(p, 0), *hi = idata_addr(p, 1);
	switch (p->em_opcode)
	{
		case op_ine:
			skiplab++;
			emitf("\tinc %s\n\tmov a,%s\n\tjnz .S%d\n\tinc %s\n.S%d:\n", lo, lo, skiplab,
			    hi, skiplab);
			break;
		case op_dee:
			skiplab++;
			emitf("\tmov a,%s\n\tjnz .S%d\n\tdec %s\n.S%d:\n\tdec %s\n", lo, skiplab, hi,
			    skiplab, lo);
			break;
		default: /* zre */
			emitf("\tmov %s,#0\n\tmov %s,#0\n", lo, hi);
	}
}

static int case_incode(long dlb); /* case.h */

static void place(int s)
{
	if (pending[0])
	{
		incode = strstr(pending, "__code:\n") != NULL;
		/* (a case descriptor read with MOVC, case.h: in .rom, which
		 * follows the code in flash on every platform) */
		inrom = pending_rodata || (!pending_named && (is_rom_dlb(pending_dlb)
		    || (pending_dlb >= 0 && case_incode(pending_dlb))));
		inidata = pending_idata;
		inidata_space = -1;
		if (inidata)
		{
			size_t k;
			for (k = 0; k < nidspace; k++)
				if (idspace_lab[k] == pending_lab)
					inidata_space = idspace[k];
		}
		pending_dlb = -1;
		pending_named = 0;
		pending_idata = 0;
		pending_rodata = 0;
		pending_lab = (size_t)-1;
	}
	if (incode)
		s = 0;
	else if (inrom && s == 1)
		s = 3;
	else if (inidata && (s == 1 || s == 2))
		s += 3; /* .idata, .ibss */
	section(s);
	if (pending[0])
	{
		if (incode)
			emitf(".OU%d:\n", ++ovl_units); /* a table, not the procedure before */
		emitf("%s", pending);
		pending[0] = 0;
	}
}

static void fatal(const char* msg, const char* arg)
{
	fprintf(stderr, "i51 be: %s%s\n", msg, arg ? arg : "");
	exit(1);
}

static void emitf(const char* format, ...)
{
	va_list args, copy;
	int length;
	size_t required, capacity;
	char* data;

	va_start(args, format);
	if (!capture_output)
	{
		length = vfprintf(stdout, format, args);
		va_end(args);
		if (length < 0)
			fatal("cannot write assembly", NULL);
		return;
	}
	va_copy(copy, args);
	length = vsnprintf(NULL, 0, format, copy);
	va_end(copy);
	if (length < 0 || (size_t)length > SIZE_MAX - capture_output->length - 1)
		fatal("assembly output is too large", NULL);
	required = capture_output->length + (size_t)length + 1;
	if (required > capture_output->capacity)
	{
		capacity = capture_output->capacity ? capture_output->capacity : 4096;
		while (capacity < required)
			capacity = capacity > SIZE_MAX / 2 ? required : capacity * 2;
		data = realloc(capture_output->data, capacity);
		if (!data)
			fatal("out of memory", NULL);
		capture_output->data = data;
		capture_output->capacity = capacity;
	}
	if (vsnprintf(capture_output->data + capture_output->length,
		capture_output->capacity - capture_output->length, format, args) != length)
		fatal("cannot format assembly", NULL);
	va_end(args);
	capture_output->length += (size_t)length;
}

static void section(int s)
{
	static const char* names[] = { ".text", ".data", ".bss", ".rom", ".idata", ".ibss" };
	if (s != sect)
	{
		emitf(".sect %s\n", names[s]);
		sect = s;
	}
}

static int frame(arith n)
{
	return (int)(n < 0 ? n : n + 4);
}

/* Operand -> "mov dptr,#..." text. */
static void dptr_cst(arith v)
{
	emitf("\tmov dptr,#%ld\n", (long)(v & 0xffff));
}

static void dptr_arg(struct e_instr* p)
{
	switch (p->em_argtype)
	{
		case cst_ptyp:
			dptr_cst(p->em_cst);
			break;
		case nof_ptyp:
			emitf("\tmov dptr,#.D%ld%s+%ld\n", (long)p->em_dlb, dlb_bias(p->em_dlb),
			    (long)p->em_off);
			break;
		case sof_ptyp:
			emitf("\tmov dptr,#%s%s+%ld\n", dpfx(p->em_dnam), p->em_dnam, (long)p->em_off);
			break;
		case pro_ptyp:
			emitf("\tmov dptr,#_%s\n", p->em_pnam);
			break;
		case ilb_ptyp:
			emitf("\tmov dptr,#.I%d_%ld\n", procno, (long)p->em_ilb);
			break;
		default:
			fatal("unexpected operand", em_mnem[p->em_opcode - sp_fmnem]);
	}
}

static void call(const char* routine)
{
	emitf("\tlcall %s\n", routine);
}

/* SP += n (asp): one LCALL for 2, 4 and 6, the commonest argument sizes;
 * A for other sizes below 256. */
static void asp(arith n)
{
	if (n == 2 || n == 4 || n == 6)
		emitf("\tlcall .asp%ld\n", (long)n);
	else if (n > 0 && n < 256)
		emitf("\tmov a,#%ld\n\tlcall .aspa\n", (long)n);
	else
	{
		dptr_cst(n);
		call(".asp");
	}
}

/* An instruction whose operand is a size: routine for the common sizes,
 * or the generic one with the size in DPTR. Implicit size (from the
 * stack): the generic one after .popdptr. */
static void sized(struct e_instr* p, const char* base)
{
	if (p->em_argtype == 0)
	{
		call(".popdptr");
		emitf("\tlcall .%sn\n", base);
	}
	else if (p->em_cst == 2 || p->em_cst == 4)
		emitf("\tlcall .%s%ld\n", base, (long)p->em_cst);
	else
	{
		dptr_cst(p->em_cst);
		emitf("\tlcall .%sn\n", base);
	}
}

/* los, sts, dus, bls, ass w: a w-byte count on the stack, into DPTR.
 * Without an operand, w itself is on the stack first (only w = 2). */
static void count(struct e_instr* p)
{
	if (p->em_argtype == 0)
		call(".popdptr");
	call(".popdptr");
}

/* Integer arithmetic: sizes 2 and 4 only. */
static void intop(struct e_instr* p, const char* base)
{
	arith s = p->em_argtype == 0 ? 2 : p->em_cst;
	if (p->em_argtype == 0)
		call(".popdptr"); /* size from the stack: only 2 supported below */
	if (s != 2 && s != 4)
		fatal("unsupported integer size for ", base);
	emitf("\tlcall .%s%ld\n", base, (long)s);
}

/* Floating point: only 4-byte floats (the descr makes double 4 bytes). */
static void fltop(struct e_instr* p, const char* base)
{
	if (p->em_argtype != cst_ptyp || p->em_cst != 4)
		fatal("only 4-byte floating point is supported: ", base);
	emitf("\tlcall .%s4\n", base);
}

static void put_ilb(struct e_instr* p)
{
	emitf(".I%d_%ld", procno, (long)p->em_ilb);
}

/* Branch on A after .tst or .cmpw: A = 0, 1 or 0xFF (negative). */
static void branch(const char* cond, struct e_instr* p)
{
	if (!strcmp(cond, "eq")) { emitf("\tjz "); put_ilb(p); emitf("\n"); }
	else if (!strcmp(cond, "ne")) { emitf("\tjnz "); put_ilb(p); emitf("\n"); }
	else if (!strcmp(cond, "lt")) { emitf("\tjb 0xe7,"); put_ilb(p); emitf("\n"); }
	else if (!strcmp(cond, "ge")) { emitf("\tjnb 0xe7,"); put_ilb(p); emitf("\n"); }
	else if (!strcmp(cond, "le"))
	{
		emitf("\tjz "); put_ilb(p); emitf("\n");
		emitf("\tjb 0xe7,"); put_ilb(p); emitf("\n");
	}
	else /* gt */
	{
		emitf("\tjz .S%d\n\tjnb 0xe7,", ++skiplab); put_ilb(p);
		emitf("\n.S%d:\n", skiplab);
	}
}

/*
 * SFR access (mach/i51/README, section 7): a byte load or store through
 * a constant address in the window 0xFF80..0xFFFF -- the C compiler's
 * "loc A; loi 1" and "loc A; sti 1" -- becomes MOV with SFR A & 0xFF.
 * A loc in the window is held back one instruction to see what follows.
 */
#define SFR_WINDOW 0xff80
static int heldloc = -1; /* held loc operand, or -1 */

/*
 * The held top of stack (I51-PLAN M3.9): a 2-byte value the EM code has
 * pushed may stay in R6:R7 instead of the EM stack in xdata. Runtime
 * routines learn of it through two bits: HIN (the top item is in R6:R7:
 * their first .pop16 or .bin2 takes it from there) and HOUT (their final
 * .push16 leaves the result in R6:R7). Only routines whose first stack
 * access is that pop, or whose last is that push, get them; anything
 * else sees the value pushed first. Labels, procedure boundaries and
 * branches see nothing held.
 */
#define HIN "0x7a"
#define HOUT "0x7b"
#define HIN2 "0x7c" /* with HIN: the item below the top is in R4:R5 */
#define TF 0x2f /* the byte that holds them (.tf, libem/i51.h) */

/* Set HIN (bit 2 of .tf), HOUT (3) and HIN2 (4) as asked: two or three
 * at once with one ORL (3 bytes) instead of a SETB (2 bytes) each. */
static void set_hbits(int hin, int hin2, int hout)
{
	int m = (hin ? 0x04 : 0) | (hout ? 0x08 : 0) | (hin2 ? 0x10 : 0);
	if (m == 0x04 || m == 0x08 || m == 0x10)
		emitf("\tsetb 0x%02x\n", 0x78 + (m == 0x04 ? 2 : m == 0x08 ? 3 : 4));
	else if (m)
		emitf("\torl 0x%02x,#0x%02x\n", TF, m);
}
#define FRA 0x0e /* .fra, the function return area (libem/i51.h) */
static int held; /* R6:R7 holds the top of the EM stack */
static int held2; /* and R4:R5 the item below it (only with held) */
static int regarg;   /* the current procedure takes its argument in R6:R7 */
static int skip_asp; /* drop the asp after a register-argument call */
static int result_held; /* and its 2-byte result is still in R6:R7 */

static void flush_held(void)
{
	if (held)
	{
		section(0); /* a rom or con may have switched to data */
		if (held2)
			emitf("\tlcall .push45\n"); /* the deeper item first */
		emitf("\tlcall .push16\n");
		held = held2 = 0;
	}
}

/* Before an instruction that consumes only the top: R4:R5 to memory. */
static void spill2(void)
{
	if (held2)
	{
		section(0);
		emitf("\tlcall .push45\n");
		held2 = 0;
	}
}

/* Before a load into R6:R7: what is there moves down to R4:R5. */
static void push_down(void)
{
	if (held)
	{
		spill2();
		emitf("\tmov 0x04,r6\n\tmov 0x05,r7\n");
		held2 = 1;
		held = 0;
	}
}

static void mnem1(struct e_instr* p);
static int blm_forward(struct e_instr* p);

/* A load that may leave its value in R6:R7 (loc, lol, loe, lfr 2). */
static int producer(struct e_instr* p)
{
	switch (p->em_opcode)
	{
		case op_loc: return p->em_argtype == cst_ptyp;
		case op_lol: case op_loe: case op_lae: case op_lpi: return 1;
		case op_lfr: return p->em_argtype == cst_ptyp && p->em_cst == 2;
	}
	return 0;
}

static int regarg_call(struct e_instr* p);
static void proc_entry(const char* name);
static int has_rentry(const char* name);
struct proc;
static arith arg_bytes(struct proc* f, int* lal);
static struct proc* find_proc(const char* name);
static arith proc_args(const char* name);

/* An instruction held_op takes its top operand from R6:R7 for. */
static int consumer(struct e_instr* p)
{
	int two = p->em_argtype == cst_ptyp && p->em_cst == 2;

	switch (p->em_opcode)
	{
		case op_stl: case op_ste:
		case op_zeq: case op_zne: case op_zlt: case op_zle: case op_zgt: case op_zge:
		case op_beq: case op_bne: case op_blt: case op_ble: case op_bgt: case op_bge:
			return 1;
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
		case op_ads: case op_sbs:
		case op_sli: case op_slu: case op_sri: case op_sru:
		case op_ret:
			return two;
		case op_cal:
			return regarg_call(p);
		case op_inc: case op_dec:
			return 1;
		case op_loi:
			return two;
	}
	return 0;
}

/* Emit a load into R6:R7 (held) instead of onto the stack. */
static void load_held(struct e_instr* p)
{
	push_down();
	if (p->em_opcode == op_loe && is_rodata(p))
		ro_load16(p, "r6", "r7");
	else if (p->em_opcode == op_loe && is_idata(p))
		emitf("\tmov r6,%s\n\tmov r7,%s\n", idata_addr(p, 0),
		    idata_byte(p) ? "#0" : idata_addr(p, 1));
	else if (p->em_opcode == op_loc)
		emitf("\tmov r6,#%d\n\tmov r7,#%d\n",
		    (int)(p->em_cst & 0xff), (int)((p->em_cst >> 8) & 0xff));
	else if (p->em_opcode == op_lae || p->em_opcode == op_lpi)
	{
		dptr_arg(p); /* an address: through DPTR */
		emitf("\tmov r6,0x82\n\tmov r7,0x83\n");
	}
	else
	{
		emitf("\tsetb " HOUT "\n");
		mnem1(p);
	}
	held = 1;
}

/*
 * One instruction of lookahead: a load is kept back until the next
 * instruction shows whether it consumes the value (then the load leaves
 * it in R6:R7) or not (then it is emitted as before, onto the stack).
 */
static struct e_instr pend;
static int pending_load;
static char pend_name[256];

static void hold_back(struct e_instr* p)
{
	pend = *p;
	if (p->em_argtype == sof_ptyp || p->em_argtype == pro_ptyp)
	{
		snprintf(pend_name, sizeof(pend_name), "%s",
		    p->em_argtype == sof_ptyp ? p->em_dnam : p->em_pnam);
		if (p->em_argtype == sof_ptyp)
			pend.em_dnam = pend_name;
		else
			pend.em_pnam = pend_name;
	}
	pending_load = 1;
}

/* Resolve a held-back load before p (or before a label: p = 0). */
static void resolve(struct e_instr* p)
{
	if (!pending_load)
		return;
	pending_load = 0;
	if (p && consumer(p))
		load_held(&pend);
	else
	{
		flush_held();
		mnem1(&pend);
	}
}

/* Instructions that work on the held value; 0 for any other. */
static int held_op(struct e_instr* p)
{
	int two = p->em_argtype == cst_ptyp && p->em_cst == 2;

	if (p->em_opcode == op_ste && is_idata(p))
	{
		spill2();
		if (!held)
			emitf("\tlcall .pop16\n");
		emitf("\tmov %s,r6\n", idata_addr(p, 0));
		if (!idata_byte(p))
			emitf("\tmov %s,r7\n", idata_addr(p, 1));
		held = 0;
		return 1;
	}
	switch (p->em_opcode)
	{
		case op_lin: case op_lni: case op_fil: case op_nop:
			return 1; /* no code */
		case op_stl: case op_ste:
		case op_zeq: case op_zne: case op_zlt: case op_zle: case op_zgt: case op_zge:
			spill2(); /* these take the top only */
			if (held)
				emitf("\tsetb " HIN "\n");
			held = 0;
			mnem1(p);
			return 1;
		case op_beq: case op_bne: case op_blt: case op_ble: case op_bgt: case op_bge:
			set_hbits(held, held2, 0);
			held = held2 = 0;
			mnem1(p);
			return 1;
		case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
		case op_ads: case op_sbs:
		case op_sli: case op_slu: case op_sri: case op_sru:
		case op_inc: case op_dec: case op_loi:
			if (!two && p->em_opcode != op_inc && p->em_opcode != op_dec)
				return 0;
			if (ro_loi(p))
				return 0; /* (mnem1: MOVC) */
			if (p->em_opcode == op_inc || p->em_opcode == op_dec || p->em_opcode == op_loi)
				spill2(); /* one operand */
			set_hbits(held, held2, 1); /* held2: two operands, both held */
			mnem1(p);
			held = 1;
			held2 = 0;
			return 1;
		case op_cal:
			if (!regarg_call(p))
				return 0;
			if (proc_args(p->em_pnam) == 2)
				spill2();
			if (!held)
				emitf("\tlcall .pop16\n");
			held = 0;
			if (proc_args(p->em_pnam) == 4 && !held2)
				emitf("\tlcall .pop45\t\t! second argument\n");
			held2 = 0;
			emitf("\tlcall _%s\t! arguments in R6:R7 (R4:R5)\n", p->em_pnam);
			skip_asp = 1;
			return 1;
		case op_ret:
			if (!two || !held)
				return 0;
			emitf("\tmov 0x%02x,r6\n\tmov 0x%02x,r7\n\tlcall .unwind\n\tret\n", FRA, FRA + 1);
			held = held2 = 0;
			return 1;
	}
	return 0;
}

static void flush_loc(void)
{
	resolve(0);
	flush_held();
	if (heldloc >= 0)
	{
		section(0);
		emitf("\tmov dptr,#%d\n", heldloc);
		emitf("\tlcall .pushd\n");
		heldloc = -1;
	}
}

/*
 * Locals of leaf procedures in idata (I51-PLAN M3.9). A procedure that
 * calls nothing, takes no local's address and reaches no other frame
 * keeps up to 16 bytes of locals at LEAF (0x30..0x3f, libem/i51.h)
 * instead of its frame in xdata: leaves never nest, so they share the
 * block; .isave saves it for interrupt handlers. A local is then one MOV.
 */
#define LEAF 0x30
#define LEAFSIZE 16
static int leaf;     /* the current procedure keeps its locals at LEAF */
static arith leafn;  /* its locals size */
static arith leafa;  /* its argument bytes, copied after the locals */
#define LEAFSP (LEAF + (int)(leafn + leafa)) /* EM SP at entry, 2 bytes */
static int leafsp;   /* it saves the EM SP at entry for ret: its EM stack
                      * is not provably back at the entry depth at every
                      * ret (ovl_balanced); else the SP is as at entry */

/* A leaf's return: the EM SP of the entry back if saved, RET. */
static void leaf_ret(void)
{
	if (leafsp)
		emitf("\tmov 0x08,0x%02x\n\tmov 0x09,0x%02x\n", LEAFSP, LEAFSP + 1);
	emitf("\tret\n");
}

static int leaf_local(struct e_instr* p)
{
	int a;

	if (leaf && p->em_opcode == op_ret)
	{
		/* No frame: restore the EM SP of the entry, return. */
		if (p->em_cst == 2)
		{
			if (!held)
				emitf("\tlcall .pop16\n");
			emitf("\tmov 0x%02x,r6\n\tmov 0x%02x,r7\n", FRA, FRA + 1);
		}
		else
			flush_held(); /* ret 0: drop nothing held */
		held = held2 = 0;
		leaf_ret();
		return 1;
	}
	if (!leaf || p->em_argtype != cst_ptyp)
		return 0;
	/* locals (n < 0) then arguments (n >= 0) */
	a = LEAF + (int)(p->em_cst + leafn);
	switch (p->em_opcode)
	{
		case op_lol:
			push_down();
			emitf("\tmov r6,0x%02x\n\tmov r7,0x%02x\n", a, a + 1);
			held = 1;
			return 1;
		case op_stl:
			spill2();
			if (!held)
				emitf("\tlcall .pop16\n");
			emitf("\tmov 0x%02x,r6\n\tmov 0x%02x,r7\n", a, a + 1);
			held = 0;
			return 1;
		case op_inl:
		case op_del:
			emitf("\tmov a,0x%02x\n\tadd a,#%d\n\tmov 0x%02x,a\n"
			       "\tmov a,0x%02x\n\taddc a,#%d\n\tmov 0x%02x,a\n",
			    a, p->em_opcode == op_inl ? 1 : 0xff, a,
			    a + 1, p->em_opcode == op_inl ? 0 : 0xff, a + 1);
			return 1;
		case op_zrl:
			emitf("\tmov 0x%02x,#0\n\tmov 0x%02x,#0\n", a, a + 1);
			return 1;
	}
	return 0;
}

/*
 * Line labels (-g, I51-PLAN M5.2): a local label ".Ll<n>_<line>" where the
 * code of each source line of the main file begins. They cost no code;
 * the linked image's symbol table then gives scripts/i51-debuginfo.py the
 * line-to-address map. Lines of other files (headers) are left out: the
 * main file is the one named by the first "fil".
 */
static int debug_lines;
/* -l: library code (ack -LIB), no SFR window check on pointer accesses:
 * the runtime libraries never point into the window, and the checks cost
 * about 7% of a small program's code. User code keeps them. */
static int no_window_checks;
static long cur_line;
static int fil_seen, in_main_file = 1;
static long fil_dlb;
static char fil_name[256];

static void line_info(struct e_instr* p)
{
	static int n;

	switch (p->em_opcode)
	{
		case op_fil:
		{
			int same;
			if (p->em_argtype == nof_ptyp)
				same = fil_seen && fil_name[0] == 0 && p->em_dlb == fil_dlb;
			else if (p->em_argtype == sof_ptyp)
				same = fil_seen && !strcmp(fil_name, p->em_dnam);
			else
				return;
			if (!fil_seen)
			{
				fil_seen = 1;
				same = 1;
				if (p->em_argtype == nof_ptyp)
					fil_dlb = p->em_dlb;
				else
					snprintf(fil_name, sizeof(fil_name), "%s", p->em_dnam);
			}
			in_main_file = same;
			return;
		}
		case op_lin:
			cur_line = p->em_cst;
			break;
		case op_lni:
			cur_line++;
			break;
		default:
			return;
	}
	if (in_main_file)
	{
		section(0);
		emitf(".Ll%d_%ld:\n", ++n, cur_line);
	}
}

static void mnem(struct e_instr* p)
{
	switch (p->em_opcode)
	{
		case op_lin: case op_lni: case op_fil: case op_nop:
			if (debug_lines)
				line_info(p);
			return; /* no code: keep any held-back load */
		case op_asp:
			if (skip_asp)
			{
				skip_asp = 0; /* the argument was never pushed */
				result_held = 1;
				return;
			}
			break;
		case op_lfr:
			if (result_held && p->em_argtype == cst_ptyp && p->em_cst == 2)
			{
				/* a register-argument leaf returns with R6:R7 = .fra */
				result_held = 0;
				held = 1;
				return;
			}
			break;
	}
	skip_asp = 0;
	result_held = 0;
	resolve(p);
	if (heldloc < 0 && leaf_local(p))
		return;
	if (heldloc >= 0)
	{
		int sfr = heldloc & 0xff;
		if ((p->em_opcode == op_loi || p->em_opcode == op_sti)
		    && p->em_argtype == cst_ptyp && p->em_cst == 1)
		{
			if (p->em_opcode == op_loi)
			{
				push_down();
				emitf("\tmov a,0x%02x\n\tmov r6,a\n\tmov r7,#0\n", sfr);
				held = 1;
			}
			else
			{
				spill2();
				if (!held)
					emitf("\tlcall .pop16\n");
				emitf("\tmov a,r6\n\tmov 0x%02x,a\n", sfr);
				held = 0;
			}
			heldloc = -1;
			return;
		}
		flush_loc();
	}
	if (p->em_opcode == op_loc && p->em_argtype == cst_ptyp
	    && (p->em_cst & 0xffff) >= SFR_WINDOW)
	{
		heldloc = (int)(p->em_cst & 0xffff);
		return;
	}
	if (producer(p))
	{
		hold_back(p);
		return;
	}
	if (held_op(p))
		return;
	flush_held();
	mnem1(p);
}

static void mnem1(struct e_instr* p)
{
	int op = p->em_opcode;
	arith n = p->em_cst;

	if ((em_flag[op - sp_fmnem] & EM_PAR) == PAR_B && p->em_argtype == cst_ptyp)
	{
		p->em_ilb = p->em_cst;
		p->em_argtype = ilb_ptyp;
	}

	if ((op == op_loe || op == op_lde) && is_rodata(p))
	{
		/* read-only data in code memory (rodata_scan): MOVC */
		if (op == op_lde)
			emitf("\tmov dptr,#%s\n\tlcall .cpush32\n", idata_addr(p, 0));
		else
		{
			ro_load16(p, "r6", "r7");
			call(".push16");
		}
		return;
	}
	if (is_idata(p))
		switch (op)
		{
			/* variables in idata (idata_scan): MOV direct */
			case op_loe:
				emitf("\tmov r6,%s\n\tmov r7,%s\n\tlcall .push16\n", idata_addr(p, 0),
				    idata_byte(p) ? "#0" : idata_addr(p, 1));
				return;
			case op_ste:
				emitf("\tlcall .pop16\n\tmov %s,r6\n", idata_addr(p, 0));
				if (!idata_byte(p))
					emitf("\tmov %s,r7\n", idata_addr(p, 1));
				return;
			case op_lde:
			case op_sde: /* 4 bytes at @R0 to or from the EM stack */
				emitf("\tmov r0,#%s\n\tlcall %s\n", idata_addr(p, 0),
				    op == op_lde ? ".ldi4" : ".sdi4");
				return;
			case op_ine: case op_dee: case op_zre:
				idata_rmw(p);
				return;
		}
	switch (op)
	{
		/* loads */
		case op_loc: dptr_cst(n); call(".pushd"); break;
		case op_ldc:
			dptr_cst(n >> 16); call(".pushd");
			dptr_cst(n); call(".pushd");
			break;
		case op_lol: dptr_cst(frame(n)); call(".lol"); break;
		case op_ldl: dptr_cst(frame(n)); call(".ldl"); break;
		case op_lal: dptr_cst(frame(n)); call(".lal"); break;
		case op_lil: dptr_cst(frame(n)); call(".lil"); break;
		case op_loe:
			dptr_arg(p);
			if (p->em_argtype == nof_ptyp && is_rom_dlb(p->em_dlb))
				emitf("\tlcall .ldp16\n\tlcall .push16\n"); /* code window */
			else
				call(".loe");
			break;
		case op_lde:
			dptr_arg(p);
			call(p->em_argtype == nof_ptyp && is_rom_dlb(p->em_dlb) ? ".cwld32" : ".lde");
			break;
		case op_lae: dptr_arg(p); call(".pushd"); break;
		case op_lpi: dptr_arg(p); call(".pushd"); break;
		case op_lof: dptr_cst(n); call(".lof"); break;
		case op_ldf: dptr_cst(n); call(".ldf"); break;
		case op_loi:
			if (ro_loi(p))
			{
				/* indexed rodata (rodata_scan): MOVC */
				call(".popdptr");
				emitf("\tclr a\n\tmovc a,@a+dptr\n\tmov r6,a\n");
				if (n == 1)
					emitf("\tmov r7,#0\n");
				else
					emitf("\tmov a,#1\n\tmovc a,@a+dptr\n\tmov r7,a\n");
				call(".push16");
				break;
			}
			sized(p, "loi");
			break;
		case op_los: count(p); call(".loin"); break;
		case op_lxl: dptr_cst(n); call(".lxl"); break;
		case op_lxa: dptr_cst(n); call(".lxa"); break;
		case op_lpb: call(".lpb"); break;
		case op_dch: call(".dch"); break;
		case op_lor: emitf("\tlcall .lor%ld\n", (long)n); break;
		case op_lfr: sized(p, "lfr"); break;

		/* stores */
		case op_stl: dptr_cst(frame(n)); call(".stl"); break;
		case op_sdl: dptr_cst(frame(n)); call(".sdl"); break;
		case op_sil: dptr_cst(frame(n)); call(".sil"); break;
		case op_ste: dptr_arg(p); call(".ste"); break;
		case op_sde: dptr_arg(p); call(".sde"); break;
		case op_stf: dptr_cst(n); call(".stf"); break;
		case op_sdf: dptr_cst(n); call(".sdf"); break;
		case op_sti: sized(p, "sti"); break;
		case op_sts: count(p); call(".stin"); break;
		case op_str: emitf("\tlcall .str%ld\n", (long)n); break;

		/* integer arithmetic */
		case op_adi: case op_adu: intop(p, "adi"); break;
		case op_sbi: case op_sbu: intop(p, "sbi"); break;
		case op_mli: case op_mlu: intop(p, "mli"); break;
		case op_dvi: intop(p, "dvi"); break;
		case op_dvu: intop(p, "dvu"); break;
		case op_rmi: intop(p, "rmi"); break;
		case op_rmu: intop(p, "rmu"); break;
		case op_ngi: intop(p, "ngi"); break;
		case op_sli: case op_slu: intop(p, "sli"); break;
		case op_sri: intop(p, "sri"); break;
		case op_sru: intop(p, "sru"); break;
		case op_rol: intop(p, "rol"); break;
		case op_ror: intop(p, "ror"); break;
		case op_inc: call(".inc"); break;
		case op_dec: call(".dec"); break;
		case op_inl: dptr_cst(frame(n)); call(".inl"); break;
		case op_del: dptr_cst(frame(n)); call(".del"); break;
		case op_ine: dptr_arg(p); call(".ine"); break;
		case op_dee: dptr_arg(p); call(".dee"); break;
		case op_zrl: dptr_cst(frame(n)); call(".zrl"); break;
		case op_zre: dptr_arg(p); call(".zre"); break;
		case op_zer: sized(p, "zer"); break;
		case op_adp: dptr_cst(n); call(".adp"); break;
		case op_ads: intop(p, "adi"); break;
		case op_sbs: intop(p, "sbi"); break;

		/* logic, sets */
		case op_and: sized(p, "and"); break;
		case op_ior: sized(p, "ior"); break;
		case op_xor: sized(p, "xor"); break;
		case op_com: sized(p, "com"); break;
		case op_inn: sized(p, "inn"); break;
		case op_set: sized(p, "set"); break;

		/* conversions: sizes on the stack */
		case op_cii: call(".cii"); break;
		case op_ciu: call(".cii"); break;
		case op_cui: call(".cuu"); break;
		case op_cuu: call(".cuu"); break;

		/* comparisons */
		case op_cmi: intop(p, "cmi"); break;
		case op_cmu: intop(p, "cmu"); break;
		case op_cmp: call(".cmu2"); break;
		case op_cms: sized(p, "cms"); break;
		case op_tlt: call(".tlt"); break;
		case op_tle: call(".tle"); break;
		case op_teq: call(".teq"); break;
		case op_tne: call(".tne"); break;
		case op_tge: call(".tge"); break;
		case op_tgt: call(".tgt"); break;

		/* branches */
		case op_bra: emitf("\tsjmp "); put_ilb(p); emitf("\n"); break;
		case op_zeq: call(".tst"); branch("eq", p); break;
		case op_zne: call(".tst"); branch("ne", p); break;
		case op_zlt: call(".tst"); branch("lt", p); break;
		case op_zle: call(".tst"); branch("le", p); break;
		case op_zgt: call(".tst"); branch("gt", p); break;
		case op_zge: call(".tst"); branch("ge", p); break;
		case op_beq: call(".cmpw"); branch("eq", p); break;
		case op_bne: call(".cmpw"); branch("ne", p); break;
		case op_blt: call(".cmpw"); branch("lt", p); break;
		case op_ble: call(".cmpw"); branch("le", p); break;
		case op_bgt: call(".cmpw"); branch("gt", p); break;
		case op_bge: call(".cmpw"); branch("ge", p); break;
		case op_csa: emitf("\tljmp .csa\n"); break;
		case op_csb: emitf("\tljmp .csb\n"); break;

		/* procedures */
		case op_cal: emitf("\tlcall _%s\n", p->em_pnam); break;
		case op_cai: call(".cai"); break;
		case op_ret: sized(p, "ret"); emitf("\tret\n"); break;
		case op_asp: asp(n); break;
		case op_ass: count(p); call(".asp"); break;
		case op_dup: sized(p, "dup"); break;
		case op_dus: count(p); call(".dupn"); break;
		case op_exg: sized(p, "exg"); break;
		case op_blm:
			if (n & BLMCODE)
			{
				/* from read-only data in code memory (rodata_scan) */
				dptr_cst(n & ~BLMCODE);
				call(".blmc");
				break;
			}
			dptr_cst(n);
			call(blm_forward(p) ? ".blmf" : ".blm");
			break;
		case op_bls: count(p); call(".blm"); break;

		/* arrays, checks, traps, system */
		case op_lar: call(".lar"); break;
		case op_sar: call(".sar"); break;
		case op_aar: call(".aar"); break;
		case op_rck: call(".rck"); break;
		case op_trp: call(".trp"); break;
		case op_sig: call(".sig"); break;
		case op_sim: call(".sim"); break;
		case op_lim: call(".lim"); break;
		case op_rtt: emitf("\tljmp .rtt\n"); break;
		case op_gto: dptr_arg(p); emitf("\tljmp .gto\n"); break;
		case op_mon: call(".mon"); break;
		case op_lin: case op_lni: case op_fil: case op_nop: break;

		/* floating point (I51-PLAN M3.10): 4 bytes, IEEE binary32 */
		case op_adf: fltop(p, "adf"); break;
		case op_sbf: fltop(p, "sbf"); break;
		case op_mlf: fltop(p, "mlf"); break;
		case op_dvf: fltop(p, "dvf"); break;
		case op_ngf: fltop(p, "ngf"); break;
		case op_cmf: fltop(p, "cmf"); break;
		case op_fif: fltop(p, "fif"); break;
		case op_fef: fltop(p, "fef"); break;
		case op_zrf: fltop(p, "zer"); break;
		case op_cif: call(".cif"); break;
		case op_cuf: call(".cuf"); break;
		case op_cfi: call(".cfi"); break;
		case op_cfu: call(".cfi"); break; /* the same routine */
		case op_cff: asp(4); break; /* 4 to 4 bytes: drop the two sizes */

		default:
			call(".unimp");
			break;
	}
}

/* A floating constant: IEEE binary32 (4 bytes) or binary64 (8),
 * little-endian, rounded to nearest by the host's strtof/strtod. */
static void fcon(struct e_instr* p)
{
	if (p->em_size == 4)
	{
		float f = strtof(p->em_string, NULL);
		uint32_t u;
		memcpy(&u, &f, 4);
		emitf("\t.data2 %lu, %lu\n", (unsigned long)(u & 0xffff),
		    (unsigned long)(u >> 16));
	}
	else if (p->em_size == 8)
	{
		double d = strtod(p->em_string, NULL);
		uint64_t u;
		int i;
		memcpy(&u, &d, 8);
		for (i = 0; i < 4; i++)
			emitf("\t.data2 %lu\n", (unsigned long)((u >> (16 * i)) & 0xffff));
	}
	else
		fatal("unsupported floating constant size", NULL);
}

static void data_item(struct e_instr* p)
{
	switch (p->em_argtype)
	{
		case cst_ptyp:
			emitf("\t.data2 %ld\n", (long)(p->em_cst & 0xffff));
			break;
		case ico_ptyp:
		case uco_ptyp:
		{
			long v = strtol(p->em_string, NULL, 0);
			if (p->em_size == 1)
				emitf("\t.data1 %ld\n", v & 0xff);
			else if (p->em_size == 2)
				emitf("\t.data2 %ld\n", v & 0xffff);
			else if (p->em_size == 4)
				emitf("\t.data2 %ld, %ld\n", v & 0xffff, (v >> 16) & 0xffff);
			else
				fatal("unsupported integer size in data", NULL);
			break;
		}
		case fco_ptyp:
			fcon(p);
			break;
		case str_ptyp:
		{
			arith i;
			for (i = 0; i < p->em_size; i++)
				emitf("\t.data1 %d\n", (unsigned char)p->em_string[i]);
			break;
		}
		case nof_ptyp:
			emitf("\t.data2 .D%ld%s+%ld\n", (long)p->em_dlb, dlb_bias(p->em_dlb),
			    (long)p->em_off);
			break;
		case sof_ptyp:
			emitf("\t.data2 _%s+%ld\n", p->em_dnam, (long)p->em_off);
			break;
		case pro_ptyp:
			emitf("\t.data2 _%s\n", p->em_pnam);
			break;
		case ilb_ptyp:
			emitf("\t.data2 .I%d_%ld\n", procno, (long)p->em_ilb);
			break;
		default:
			fatal("unexpected data item", NULL);
	}
}

/* Interrupt handlers (mach/i51/README, section 7): a procedure with one
 * of these names gets the vector stub (.vec_<name>) the platform's
 * vector jumps to; libem's default one just returns. */
static const char* isr_names[] = {
	"isr_int0", "isr_timer0", "isr_int1", "isr_timer1", "isr_uart",
	"isr_adc", "isr_lvd", "isr_pca", "isr_uart2", "isr_spi",
	"isr_int2", "isr_int3", "isr_timer2", NULL
};

static void isr_stub(const char* name)
{
	int i;
	for (i = 0; isr_names[i]; i++)
		if (!strcmp(name, isr_names[i]))
		{
			emitf(".define .vec_%s\n.vec_%s:\n\tpush 0xd0\n\tpush 0xe0\n"
			       "\tpush 0x82\n\tpush 0x83\n\tlcall .isave\n\tlcall _%s\n"
			       "\tljmp .irestore\n", name, name, name);
			return;
		}
}


/*
 * Light interrupt stubs. isr_stub's stub saves everything the runtime
 * might be using (.isave: B, R0..R7, the EM registers, scratch and leaf
 * locals), because a handler may call anything. When the handler's own
 * code is known to touch no runtime state - every instruction a plain
 * 8051 one, no call, no jump out of it, no runtime symbol, as in a
 * Turbo51-style handler that updates SFRs and globals - the stub
 * saves PSW and ACC, and B, DPTR and R0..R7 only as far as the handler
 * names them. Anything not understood keeps the full stub.
 */
static const char* const mnem51[] = {
	"acall", "add", "addc", "ajmp", "anl", "cjne", "clr", "cpl", "da", "dec",
	"div", "djnz", "inc", "jb", "jbc", "jc", "jmp", "jnb", "jnc", "jnz", "jz",
	"lcall", "ljmp", "mov", "movc", "movx", "mul", "nop", "orl", "pop", "push",
	"ret", "reti", "rl", "rlc", "rr", "rrc", "setb", "sjmp", "subb", "swap",
	"xch", "xchd", "xrl", NULL
};

#define ISR_B 0x100
#define ISR_DPTR 0x200

static int isr_word(const char* w, size_t n, const char* const* list)
{
	int i;
	for (i = 0; list[i]; i++)
		if (strlen(list[i]) == n && !strncmp(list[i], w, n))
			return 1;
	return 0;
}

/* Whether the region [from, to) defines the label w (n bytes). */
static int isr_has_label(const char* from, const char* to, const char* w, size_t n)
{
	const char* p = from;
	while (p < to)
	{
		const char* e = memchr(p, '\n', (size_t)(to - p));
		if (!e)
			e = to;
		if ((size_t)(e - p) == n + 1 && !strncmp(p, w, n) && p[n] == ':')
			return 1;
		p = e + 1;
	}
	return 0;
}

/* What the handler's code in [from, to) uses: R0..R7 as bits 0..7, ISR_B,
 * ISR_DPTR; or -1 when it needs the full stub. */
static int isr_uses(const char* from, const char* to)
{
	int used = 0, text = 1;
	const char* p = from;

	while (p < to)
	{
		const char* e = memchr(p, '\n', (size_t)(to - p));
		const char *q, *m;
		size_t mn;
		int target;

		if (!e)
			e = to;
		q = p;
		p = e + 1;
		if (!strncmp(q, ".sect ", 6))
		{
			text = !strncmp(q, ".sect .text", 11);
			continue;
		}
		if (!text || *q != '\t')
			continue; /* labels, data and directives */
		while (q < e && isspace((unsigned char)*q))
			q++;
		if (q == e || *q == '!')
			continue;
		if (*q == '.')
			return -1; /* a directive inside the code */
		m = q;
		while (q < e && isalpha((unsigned char)*q))
			q++;
		mn = (size_t)(q - m);
		if (!isr_word(m, mn, mnem51))
			return -1;
		/* .dpwin (libem stack.s), the SFR window check before a
		 * computed MOVX, uses only A and PSW unless it traps, and a
		 * memory fault in a handler does not return */
		if (mn == 5 && !strncmp(m, "lcall", 5))
		{
			const char* t = q;
			while (t < e && isspace((unsigned char)*t))
				t++;
			if ((size_t)(e - t) == 6 && !strncmp(t, ".dpwin", 6))
				continue;
		}
		if ((mn == 5 && (!strncmp(m, "lcall", 5) || !strncmp(m, "acall", 5)))
		    || (mn == 4 && !strncmp(m, "reti", 4))
		    || (mn == 3 && !strncmp(m, "jmp", 3)))
			return -1;
		/* a jump's target (its last operand) must be a label here */
		target = (m[0] == 'j' && strncmp(m, "jmp", 3)) || !strncmp(m, "ljmp", 4)
		    || !strncmp(m, "ajmp", 4) || !strncmp(m, "sjmp", 4)
		    || !strncmp(m, "cjne", 4) || !strncmp(m, "djnz", 4);
		if (target)
		{
			const char* t = e;
			while (t > q && t[-1] != ',' && !isspace((unsigned char)t[-1]))
				t--;
			if (!isr_has_label(from, to, t, (size_t)(e - t)))
				return -1;
		}
		/* the operands */
		while (q < e)
		{
			const char *op = q, *oe, *w;
			int imm = 0, ident = 0;

			while (q < e && *q != ',')
				q++;
			oe = q;
			if (q < e)
				q++;
			while (op < oe && isspace((unsigned char)*op))
				op++;
			if (op < oe && *op == '#')
				imm = 1;
			/* identifiers */
			for (w = op; w < oe;)
			{
				const char* ws;
				size_t wn;

				if (*w == '0' && w + 1 < oe && (w[1] == 'x' || w[1] == 'X'))
				{
					/* a number: an address unless immediate or an offset */
					long v = strtol(w, NULL, 16);
					int offset = w > op && w[-1] == '+';
					ws = w + 2;
					while (ws < oe && isxdigit((unsigned char)*ws))
						ws++;
					if (!imm && !offset)
					{
						if (v >= 0 && v <= 7)
							used |= 1 << v;
						else if (v == 0xf0)
							used |= ISR_B;
						else if (v == 0x82 || v == 0x83)
							used |= ISR_DPTR;
					}
					w = ws;
					continue;
				}
				if (isdigit((unsigned char)*w))
				{
					long v = strtol(w, NULL, 10);
					int offset = w > op && w[-1] == '+';
					while (w < oe && isalnum((unsigned char)*w))
						w++;
					if (!imm && !offset && v >= 0 && v <= 7 && !ident)
						used |= 1 << v;
					continue;
				}
				if (!(isalpha((unsigned char)*w) || *w == '_' || *w == '.'))
				{
					w++;
					continue;
				}
				ws = w;
				while (w < oe && (isalnum((unsigned char)*w) || *w == '_' || *w == '.'))
					w++;
				wn = (size_t)(w - ws);
				ident = 1;
				if ((wn == 1 && *ws == 'a') || (wn == 3 && !strncmp(ws, "acc", 3))
				    || (wn == 1 && *ws == 'c'))
					continue; /* saved anyway, or PSW */
				if (wn == 2 && !strncmp(ws, "ab", 2))
					used |= ISR_B;
				else if (wn == 1 && *ws == 'b')
					used |= ISR_B;
				else if ((wn == 4 && !strncmp(ws, "dptr", 4))
				    || (wn == 3 && (!strncmp(ws, "dpl", 3) || !strncmp(ws, "dph", 3))))
					used |= ISR_DPTR;
				else if (wn == 2 && ws[0] == 'r' && ws[1] >= '0' && ws[1] <= '7')
					used |= 1 << (ws[1] - '0');
				else if (wn == 3 && ws[0] == 'a' && ws[1] == 'r' && ws[2] >= '0' && ws[2] <= '7')
					used |= 1 << (ws[2] - '0');
				else if (*ws == '_')
					; /* a variable or routine of the program */
				else if (wn > 2 && ws[0] == '.' && ws[1] == 'D' && isdigit((unsigned char)ws[2]))
					; /* a data label */
				else if (!isr_has_label(from, to, ws, wn))
					return -1; /* runtime state */
			}
		}
	}
	return used;
}

/*
 * Inline assembly (em_pc: Turbo51's asm ... end and Assembler procedures):
 * "mes 15, <text>" in a procedure, its text already in this assembler's
 * syntax. It is emitted as a placeholder line, "\t.asm <n>", which every
 * peephole scan stops at (a directive), and put in at the end (asm_expand).
 * The front end also puts "mes 11" in the procedure: no register pool, not
 * light or bare (ra.h), and not a leaf (is_leaf).
 */
static char* dup_bytes(const char* s, size_t n);
static char** asm_texts;
static int nasm;

static void asm_block(struct e_instr* p, struct e_instr* end)
{
	struct e_instr* a = p + 1;

	if (a >= end || a->em_type != EM_MESARG || a->em_argtype != str_ptyp)
		fatal("mes 15 without its text", NULL);
	asm_texts = realloc(asm_texts, (size_t)(nasm + 1) * sizeof(*asm_texts));
	if (!asm_texts)
		fatal("out of memory", NULL);
	asm_texts[nasm] = dup_bytes(a->em_string, a->em_size);
	{
		/* Result (em_pc: ".fra"): the function return area, and the
		 * EM stack pointer (".spl", ".sph": an argument on the EM
		 * stack, em_pc's driver thunks), which libem addresses by
		 * number (libem/i51.h) */
		static const struct { const char* name; int addr; } rt[] = {
			{ ".fra", FRA }, { ".spl", 0x08 }, { ".sph", 0x09 },
		};
		char* r;
		size_t k;
		for (k = 0; k < sizeof rt / sizeof rt[0]; k++)
			while ((r = strstr(asm_texts[nasm], rt[k].name)) != NULL
			    && !(isalnum((unsigned char)r[4]) || r[4] == '_'))
			{
				char f[8];
				snprintf(f, sizeof f, "0x%02x", rt[k].addr);
				memcpy(r, f, 4); /* (as long as the name) */
			}
	}
	{
		/* ".Ipl<n>" (em_pc): the procedure's EM label n, a Pascal
		 * label the block jumps to (put_ilb) */
		char *t = asm_texts[nasm], *r, *o;
		size_t n = 0;
		for (r = t; (r = strstr(r, ".Ipl")) != NULL; r += 4)
			n++;
		if (n)
		{
			char* out = malloc(strlen(t) + n * 16 + 1);
			if (!out)
				fatal("out of memory", NULL);
			for (o = out, r = t; *r;)
				if (!strncmp(r, ".Ipl", 4))
				{
					o += sprintf(o, ".I%d_", procno);
					r += 4;
				}
				else
					*o++ = *r++;
			*o = 0;
			free(t);
			asm_texts[nasm] = out;
		}
	}
	section(0);
	emitf("\t.asm %d\n", nasm++);
}

static char* asm_expand(char* text)
{
	size_t len = 0, n;
	char *p, *out, *o;
	int i;

	if (!nasm)
		return text;
	for (i = 0; i < nasm; i++)
		len += strlen(asm_texts[i]);
	out = malloc(strlen(text) + len + 1);
	if (!out)
		fatal("out of memory", NULL);
	o = out;
	p = text;
	while (*p)
	{
		char* e = strchr(p, '\n');
		n = e ? (size_t)(e - p + 1) : strlen(p);
		if (!strncmp(p, "\t.asm ", 6) && (i = atoi(p + 6)) >= 0 && i < nasm)
		{
			strcpy(o, asm_texts[i]);
			o += strlen(o);
		}
		else
		{
			memcpy(o, p, n);
			o += n;
		}
		p += n;
	}
	*o = 0;
	free(text);
	return out;
}

static char* light_isrs(char* text)
{
	int i;

	for (i = 0; isr_names[i]; i++)
	{
		char stub[256], label[64], light[512];
		char *s, *b, *end, *out;
		int used, r, n;
		size_t len;

		snprintf(stub, sizeof(stub), ".vec_%s:\n\tpush 0xd0\n\tpush 0xe0\n"
		    "\tpush 0x82\n\tpush 0x83\n\tlcall .isave\n\tlcall _%s\n"
		    "\tljmp .irestore\n", isr_names[i], isr_names[i]);
		snprintf(label, sizeof(label), "\n_%s:\n", isr_names[i]);
		if (!(s = strstr(text, stub)) || !(b = strstr(text, label)))
			continue;
		b += strlen(label);
		end = strstr(b, "\n.OU");
		if (!end)
			end = b + strlen(b);
		used = isr_uses(b, end);
		if (used < 0)
			continue;
		n = snprintf(light, sizeof(light), ".vec_%s:\n\tpush 0xd0\n\tpush 0xe0\n",
		    isr_names[i]);
		if (used & ISR_B)
			n += snprintf(light + n, sizeof(light) - n, "\tpush 0xf0\n");
		if (used & ISR_DPTR)
			n += snprintf(light + n, sizeof(light) - n, "\tpush 0x82\n\tpush 0x83\n");
		for (r = 0; r < 8; r++)
			if (used & (1 << r))
				n += snprintf(light + n, sizeof(light) - n, "\tpush 0x0%d\n", r);
		n += snprintf(light + n, sizeof(light) - n, "\tlcall _%s\n", isr_names[i]);
		for (r = 7; r >= 0; r--)
			if (used & (1 << r))
				n += snprintf(light + n, sizeof(light) - n, "\tpop 0x0%d\n", r);
		if (used & ISR_DPTR)
			n += snprintf(light + n, sizeof(light) - n, "\tpop 0x83\n\tpop 0x82\n");
		if (used & ISR_B)
			n += snprintf(light + n, sizeof(light) - n, "\tpop 0xf0\n");
		n += snprintf(light + n, sizeof(light) - n, "\tpop 0xe0\n\tpop 0xd0\n\treti\n");
		len = strlen(text) - strlen(stub) + (size_t)n + 1;
		out = malloc(len);
		if (!out)
			fatal("out of memory", NULL);
		memcpy(out, text, (size_t)(s - text));
		memcpy(out + (s - text), light, (size_t)n);
		strcpy(out + (s - text) + n, s + strlen(stub));
		free(text);
		text = out;
	}
	return text;
}

static void pseudo(struct e_instr* p)
{
	switch (p->em_opcode)
	{
		case ps_exp:
		case ps_exa:
			if (p->em_argtype == pro_ptyp)
			{
				emitf(".define _%s\n", p->em_pnam);
				if (has_rentry(p->em_pnam))
					emitf(".define .R2_%s, .R4_%s, .R6_%s\n", p->em_pnam, p->em_pnam,
					    p->em_pnam);
			}
			else if (p->em_argtype == nof_ptyp)
				emitf(".define .D%ld\n", (long)p->em_dlb);
			else
				emitf(".define _%s\n", p->em_dnam);
			break;
		case ps_inp:
		case ps_ina:
			break;
		case ps_con:
		case ps_rom:
			/* All EM data lives in xdata (README, section 2). */
			place(1);
			data_item(p);
			break;
		case ps_bss:
		case ps_hol:
			if (p->em_argtype == cst_ptyp && p->em_cst == 0)
			{
				place(2);
				emitf("\t.space %ld\n", (long)(inidata && inidata_space >= 0
				    ? inidata_space : EM_bsssize));
			}
			else
			{
				arith i;
				place(1);
				for (i = 0; i < EM_bsssize; i += 2)
					data_item(p);
			}
			break;
		case ps_pro:
			procno++;
			section(0);
			if (!ovl_second) /* (after a static variant: at its .OF_ marker) */
			{
				isr_stub(p->em_pnam);
				proc_entry(p->em_pnam);
			}
			hasnloc = p->em_nlocals != -1;
			if (leaf)
			{
				/* No frame: the arguments (at the EM SP) are copied
				 * after the locals, and the SP is kept for ret
				 * unless the EM stack is balanced (leafsp). */
				int i;
				hasnloc = 1;
				if (leafsp)
					emitf("\tmov 0x%02x,0x08\n\tmov 0x%02x,0x09\n", LEAFSP, LEAFSP + 1);
				if (leafa >= 3 && !regarg)
				{
					/* three bytes or more: the runtime's loop */
					emitf("\tmov r0,#0x%02x\n\tmov r2,#%d\n\tlcall .sfargi\n",
					    LEAF + (int)leafn, (int)leafa);
					break;
				}
				if (leafa && !regarg)
					emitf("\tmov 0x82,0x08\n\tmov 0x83,0x09\n"); /* DPTR := EM SP */
				if (regarg)
				{
					/* the argument comes in R6:R7 (register arguments) */
					emitf("\tmov 0x%02x,r6\n\tmov 0x%02x,r7\n",
					    LEAF + (int)leafn, LEAF + (int)leafn + 1);
					if (leafa >= 4)
						emitf("\tmov 0x%02x,r4\n\tmov 0x%02x,r5\n",
						    LEAF + (int)leafn + 2, LEAF + (int)leafn + 3);
					if (leafa == 6) /* (exported: .R6_) */
						emitf("\tmov 0x%02x,r2\n\tmov 0x%02x,r3\n",
						    LEAF + (int)leafn + 4, LEAF + (int)leafn + 5);
					break;
				}
				for (i = 0; i < leafa; i++)
					emitf("\tmovx a,@dptr\n\tmov 0x%02x,a\n%s",
					    LEAF + (int)leafn + i, i + 1 < leafa ? "\tinc dptr\n" : "");
				break;
			}
			else if (hasnloc)
				dptr_cst(p->em_nlocals);
			else
				emitf("\tmov dptr,#.N%d\n", procno);
			call(".pro");
			break;
		case ps_end:
			if (!hasnloc)
				emitf(".N%d = %ld\n", procno, (long)p->em_cst);
			break;
		case ps_exc:
		case ps_mes:
			break;
		default:
			fatal("unsupported pseudo instruction", NULL);
	}
}

static void dispatch(struct e_instr* p);

/* A procedure is buffered from pro to end, to decide whether it is a leaf. */
static struct e_instr* body;
static arith* bodyhol; /* EM_holsize (EM_bsssize) as read with each one */
static size_t nbody, maxbody;

static char* dup_bytes(const char* s, size_t n)
{
	char* d = malloc(n + 1);
	if (!d)
		fatal("out of memory", NULL);
	memcpy(d, s, n);
	d[n] = 0;
	return d;
}

/*
 * Data labels the file accesses as volatile: cemcom.ansi puts a nop
 * after each volatile access (before folding, which leaves nops of its
 * own). The peephole keeps every access to them (ra.h, ram_plain).
 */
static char** vol_labels;
static size_t nvol;

/* The front end's nops are marked here, apart from the folding's: em_argtype
 * VOLNOP, em_cst the EM offset of the local or argument the access before
 * it names (a word or byte one), VOL_NOLOCAL if it names none (a data
 * label, a load or store through a pointer), VOL_UNKNOWN if there is no
 * access before it to look at. (ra.h, pool_plan) */
#define VOLNOP 0x4000
#define VOL_NOLOCAL 0x7ffffffeL
#define VOL_UNKNOWN 0x7fffffffL

static void note_volatile(void)
{
	size_t i, j;
	for (i = 0; i < nbody; i++)
	{
		if (body[i].em_type != EM_MNEM || body[i].em_opcode != op_nop)
			continue;
		body[i].em_cst = VOL_UNKNOWN;
		if (i > 0 && body[i - 1].em_type == EM_MNEM)
		{
			struct e_instr* q = &body[i - 1];
			body[i].em_cst = VOL_NOLOCAL;
			if ((q->em_opcode == op_loi || q->em_opcode == op_sti) && i > 1
			    && body[i - 2].em_type == EM_MNEM && body[i - 2].em_opcode == op_lal)
				q = &body[i - 2]; /* lal x; loi n */
			switch (q->em_opcode)
			{
				case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
				case op_lil: case op_sil: case op_ldl: case op_sdl: case op_lal:
					if (q->em_argtype == cst_ptyp)
						body[i].em_cst = q->em_cst;
					break;
			}
		}
		body[i].em_argtype = VOLNOP;
		for (j = i; j-- > 0 && i - j <= 4;)
		{
			struct e_instr* q = &body[j];
			char buf[160];
			if (q->em_type != EM_MNEM || q->em_opcode == op_nop)
				break;
			if (q->em_argtype == nof_ptyp)
				snprintf(buf, sizeof buf, ".D%ld", (long)q->em_dlb);
			else if (q->em_argtype == sof_ptyp)
				snprintf(buf, sizeof buf, "%s%s", dpfx(q->em_dnam), q->em_dnam);
			else
				continue;
			vol_labels = realloc(vol_labels, (nvol + 1) * sizeof *vol_labels);
			if (!vol_labels)
				fatal("out of memory", NULL);
			vol_labels[nvol++] = dup_bytes(buf, strlen(buf));
		}
	}
}

/* Operand a (label+offset) names a volatile data label. */
static int volatile_label(const char* a)
{
	size_t i, len = strcspn(a, "+");
	for (i = 0; i < nvol; i++)
		if (strlen(vol_labels[i]) == len && !strncmp(vol_labels[i], a, len))
			return 1;
	return 0;
}

static void keep(struct e_instr* p)
{
	struct e_instr* c;

	if (nbody == maxbody)
	{
		maxbody = maxbody ? 2 * maxbody : 256;
		body = realloc(body, maxbody * sizeof(*body));
		bodyhol = realloc(bodyhol, maxbody * sizeof(*bodyhol));
		if (!body || !bodyhol)
			fatal("out of memory", NULL);
	}
	bodyhol[nbody] = EM_holsize; /* a reader global: replayed later */
	c = &body[nbody++];
	*c = *p;
	if (p->em_type == EM_DEFDNAM)
		c->em_dnam = dup_bytes(p->em_dnam, strlen(p->em_dnam));
	else if (p->em_type == EM_MESARG && p->em_argtype == str_ptyp)
		c->em_string = dup_bytes(p->em_string, p->em_size);
	else if (p->em_type == EM_MNEM || p->em_type == EM_PSEU)
		switch (p->em_argtype)
		{
			case sof_ptyp: c->em_dnam = dup_bytes(p->em_dnam, strlen(p->em_dnam)); break;
			case pro_ptyp: c->em_pnam = dup_bytes(p->em_pnam, strlen(p->em_pnam)); break;
			case str_ptyp: c->em_string = dup_bytes(p->em_string, p->em_size); break;
			case ico_ptyp: case uco_ptyp: case fco_ptyp:
				c->em_string = dup_bytes(p->em_string, strlen(p->em_string));
				break;
		}
}

/* Whether the buffered procedure (body[0] is its pro) can keep its
 * locals at LEAF; sets leafn. */
static int is_leaf(size_t from, size_t to, arith nlocals)
{
	size_t i;

	arith args = 0;

	if (nlocals < 0)
		return 0;
	for (i = from + 1; i < to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_STARTMES && p->em_cst == MS_ASM)
			return 0; /* inline assembly may call anything */
		if (p->em_type != EM_MNEM)
			continue;
		switch (p->em_opcode)
		{
			case op_cal: case op_cai: case op_lal: case op_lxl: case op_lxa:
			case op_lpb: case op_dch: case op_lor: case op_str: case op_gto:
			case op_rtt: /* a trap handler returns by unwinding its frame */
			case op_lil: case op_sil: case op_ldl: case op_sdl:
				return 0;
			case op_ret:
				if (p->em_argtype != cst_ptyp || (p->em_cst != 0 && p->em_cst != 2))
					return 0;
				break;
			case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
				if (p->em_argtype != cst_ptyp)
					return 0;
				/* a 2-byte local must lie wholly in the block */
				if (p->em_cst < 0 && p->em_cst + 2 > 0)
					return 0;
				if (p->em_cst >= 0 && p->em_cst + 2 > args)
					args = p->em_cst + 2;
				break;
		}
	}
	if (nlocals + args + 2 > LEAFSIZE)
		return 0;
	if (!nlocals && !args && (!getenv("I51_RA") || atoi(getenv("I51_RA")) >= 2))
		return 0; /* nothing to keep: a bare procedure (ra.h) */
	leafn = nlocals;
	leafa = args;
	return 1;
}

/*
 * Register arguments (I51-PLAN M3.9). The whole file is read first, so
 * every call of a procedure that is not exported and whose address is
 * never taken is in view. If such a procedure is a frameless leaf with
 * 2 or 4 bytes of arguments, and every call of it is followed by an asp
 * of exactly that size, the caller passes the first argument in R6:R7
 * (often already there: the held top of stack) and the second in R4:R5
 * instead of leaving them on the stack, and drops the asp; the procedure
 * stores them into its idata argument slots and returns in R6:R7.
 */
struct proc {
	const char* name;
	size_t from, to; /* body[from] is its pro, body[to - 1] its end */
	arith nlocals;
	int leaf, regarg;
	arith leafn, leafa;
	int light; /* no frame, register arguments (ra.h) */
	int bare;  /* no frame: no locals and nothing reaches LB (ra.h) */
	int exp;   /* exported (ps_exp) */
	int taken; /* its address is taken in this file */
	int rkind; /* its register entries .R2_/.R4_<name> (M3.24): RK_* */
	int rn;    /* argument bytes in registers */
};
#define RK_NONE 0   /* none: callers push (an excluded name) */
#define RK_ALIAS 1  /* .R2_f and .R4_f are _f: the body reads no argument */
#define RK_NATIVE 2 /* _f: argument loads, then .R4_f: and a body taking R4..R7 */
#define RK_FRM 3    /* .R4_f: lcall .rfrm4, then _f: (the arguments pushed) */
#define RK_VAR 4    /* static variant native, frame variant through .rfrmN */
static struct proc* procs;
static size_t nprocs;
static int cms4_sites; /* ldc; cms 4; zeq/zne in the file (analyse) */
#define CMS4_INLINE 5 /* ra.h inlines them up to this many */

static struct proc* find_proc(const char* name)
{
	size_t i;
	for (i = 0; i < nprocs; i++)
		if (!strcmp(procs[i].name, name))
			return &procs[i];
	return NULL;
}

static arith proc_args(const char* name)
{
	return find_proc(name)->leafa;
}

/*
 * Register entries (I51-PLAN M3.24, M3.25). A direct call of a procedure
 * that is exported or not in this file, followed by an asp of 2, 4 or 6,
 * passes the argument bytes in R6:R7 (the first word, at the EM SP), R4:R5
 * (the next) and R2:R3 (the third) and calls .R2_/.R4_/.R6_<name> instead
 * of _<name>; the asp goes (a larger one drops the bytes beyond the sixth).
 * Every exported procedure has all entries: _<name> keeps the EM
 * convention (pointers, assembly, the names below), .R2_/.R4_/.R6_<name>
 * are RK_*. The result is in .fra either way. I51_RARGS=0 turns the
 * callers' side off, I51_RARGS=1 keeps it to asp 2 and 4.
 */
static int rargs_on(void)
{
	static int on = -1;
	if (on < 0)
	{
		const char* e = getenv("I51_RARGS");
		on = e ? atoi(e) : 2;
	}
	return on;
}

/* Names whose callers always push: routines that read the hardware stack
 * or the caller's frame (the coroutine switches), and the assembly
 * routines of the runtime without a register entry. setjmp and longjmp
 * have register entries (lang/cem/libcc.ansi/i51/setjmp.s). */
static int rcall_excluded(const char* name)
{
	static const char* const no[] = {
		"topsave", "topload", "top_save", "top_load", "top_size", "topsize", "i51_hwsave", "i51_hwload",
		"i51_hwsize", "code_read8", "code_read16", "code_memcpy",
		"exit", "_exit", "main", "_m_a_i_n", NULL
	};
	int i;
	for (i = 0; no[i]; i++)
		if (!strcmp(name, no[i]))
			return 1;
	return 0;
}

/* Whether a call of name with asp n may use the register entry. A call
 * that drops 6 bytes or more passes the first 6 in R6:R7, R4:R5 and R2:R3
 * to .R6_<name>; any further bytes stay on the EM stack, where the callee
 * reads them after the register words (README section 4), and its asp
 * drops those. I51_RARGS=1 keeps the M3.24 rule (2 or 4 bytes only). */
static int rcall_ok(const char* name, arith n)
{
	struct proc* f;
	if (!rargs_on() || n < 2 || (n & 1) || (n > 4 && rargs_on() < 2) || rcall_excluded(name))
		return 0;
	f = find_proc(name);
	return !f || (f->exp && f->rkind != RK_NONE);
}

static int has_rentry(const char* name)
{
	struct proc* f = find_proc(name);
	return f && f->exp && f->rkind != RK_NONE;
}

/* The EM entry of a body taking its arguments in registers: R6:R7, R4:R5
 * and R2:R3 from the EM stack, which keeps them (the caller drops them).
 * led drops these lines where nothing calls the EM entry. */
static void sarg_inline(int n)
{
	emitf("\tmov 0x82,0x08\n\tmov 0x83,0x09\n\tmovx a,@dptr\n\tmov r6,a\n"
	       "\tinc dptr\n\tmovx a,@dptr\n\tmov r7,a\n");
	if (n >= 4)
		emitf("\tinc dptr\n\tmovx a,@dptr\n\tmov r4,a\n\tinc dptr\n"
		       "\tmovx a,@dptr\n\tmov r5,a\n");
	if (n == 6)
		emitf("\tinc dptr\n\tmovx a,@dptr\n\tmov r2,a\n\tinc dptr\n"
		       "\tmovx a,@dptr\n\tmov r3,a\n");
}

/* A caller that passes 2 bytes to a body taking 4 (EM code may leave an
 * argument on the stack for the next call, Occam does): .R2_<name> takes
 * the second word from the EM SP, where the caller left it. */
static void r2_adapter(const char* name)
{
	emitf(".R2_%s:\n\tmov 0x82,0x08\n\tmov 0x83,0x09\n\tmovx a,@dptr\n\tmov r4,a\n"
	       "\tinc dptr\n\tmovx a,@dptr\n\tmov r5,a\n\tljmp .R4_%s\n", name, name);
}

/* The same for a body taking 6 bytes: .R2_<name> takes R4:R5 and R2:R3,
 * .R4_<name> R2:R3 from the EM SP, and both go to .R6_<name>. */
static void r6_adapters(const char* name)
{
	emitf(".R2_%s:\n\tmov 0x82,0x08\n\tmov 0x83,0x09\n\tmovx a,@dptr\n\tmov r4,a\n"
	       "\tinc dptr\n\tmovx a,@dptr\n\tmov r5,a\n\tinc dptr\n\tmovx a,@dptr\n"
	       "\tmov r2,a\n\tinc dptr\n\tmovx a,@dptr\n\tmov r3,a\n\tljmp .R6_%s\n", name, name);
	emitf(".R4_%s:\n\tmov 0x82,0x08\n\tmov 0x83,0x09\n\tmovx a,@dptr\n\tmov r2,a\n"
	       "\tinc dptr\n\tmovx a,@dptr\n\tmov r3,a\n\tljmp .R6_%s\n", name, name);
}

/* A procedure's entry label, and its register entries where they are
 * here: .R2_<name> for callers that pass 2 bytes, .R4_<name> for 4 (README
 * section 4). led drops those nothing reaches. */
static void proc_entry(const char* name)
{
	struct proc* f = find_proc(name);
	int k = f && f->exp ? f->rkind : RK_NONE;
	if (k == RK_FRM)
		emitf(".R6_%s:\n\tlcall .rfrm6\n\tljmp _%s\n"
		       ".R2_%s:\n\tlcall .rfrm2\n\tljmp _%s\n.R4_%s:\n\tlcall .rfrm4\n",
		    name, name, name, name, name);
	if (k == RK_NATIVE && f->rn == 4)
		r2_adapter(name);
	if (k == RK_NATIVE && f->rn == 6)
		r6_adapters(name);
	emitf("_%s:\n", name);
	if (k == RK_ALIAS)
		emitf(".R2_%s:\n.R4_%s:\n.R6_%s:\n", name, name, name);
	else if (k == RK_NATIVE)
	{
		sarg_inline(f->rn);
		if (f->rn == 2)
			emitf(".R2_%s:\n", name);
		if (f->rn <= 4)
			emitf(".R4_%s:\n", name); /* (.R6_: R2:R3 unread) */
		emitf(".R6_%s:\n", name);
	}
}

static int regarg_call(struct e_instr* p)
{
	struct proc* f;
	return p->em_opcode == op_cal && (f = find_proc(p->em_pnam)) && f->regarg;
}

/* romdlb[d]: 0 not (yet) known, 1 in .rom, 2 must stay in xdata. */
static void rom_set(long d, int v)
{
	if (d < 0)
		return;
	if (d >= nromdlb)
	{
		long n = nromdlb ? nromdlb : 256;
		while (n <= d)
			n *= 2;
		romdlb = realloc(romdlb, n);
		if (!romdlb)
			fatal("out of memory", NULL);
		memset(romdlb + nromdlb, 0, n - nromdlb);
		nromdlb = n;
	}
	if (romdlb[d] != 2)
		romdlb[d] = v;
}

/*
 * Which data objects go into .rom (the code window, -c). An object is a
 * group of labels and the data pseudos after it up to the next label,
 * as place() sees it. It moves if its labels are all numeric, its data
 * is all `rom`, and no instruction other than lae (an address), loe and
 * lde (loads: MOVC) or fil (no code) names one of its labels.
 */
static void rom_scan(void)
{
	size_t i, j, k;

	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_MNEM && p->em_argtype == nof_ptyp
		    && p->em_opcode != op_lae && p->em_opcode != op_fil
		    && p->em_opcode != op_loe && p->em_opcode != op_lde)
			rom_set(p->em_dlb, 2);
	}
	for (i = 0; i < nbody; i = k)
	{
		int named = 0, all_rom = 1, items = 0, banned = 0;
		if (body[i].em_type != EM_DEFDLB && body[i].em_type != EM_DEFDNAM)
		{
			k = i + 1;
			continue;
		}
		for (j = i; j < nbody && (body[j].em_type == EM_DEFDLB || body[j].em_type == EM_DEFDNAM); j++)
		{
			if (body[j].em_type == EM_DEFDNAM)
				named = 1;
			else if (body[j].em_dlb < nromdlb && romdlb[body[j].em_dlb] == 2)
				banned = 1;
		}
		for (k = j; k < nbody && body[k].em_type != EM_DEFDLB && body[k].em_type != EM_DEFDNAM; k++)
		{
			struct e_instr* q = &body[k];
			if (q->em_type != EM_PSEU)
				continue;
			switch (q->em_opcode)
			{
				case ps_rom: items++; break;
				case ps_con: case ps_bss: case ps_hol: all_rom = 0; break;
			}
		}
		for (; i < j; i++)
			if (body[i].em_type == EM_DEFDLB)
				rom_set(body[i].em_dlb, !named && !banned && all_rom && items
				    && !(body[i].em_dlb < nrodlb && rodlb[body[i].em_dlb]) ? 1 : 2);
	}
}

/*
 * Variables in internal RAM (mach/i51/README, sections 2 and 4). A data
 * object -- a group of labels and the data up to the next label, as in
 * rom_scan -- moves from xdata to idata when nothing can tell: no
 * pointer to it exists. That holds when every reference in the file is
 *   loe ste ine dee zre (2 bytes), lde sde (4 bytes), or
 *   lae immediately followed by loi or sti of 1, 2 or 4 bytes,
 * within the object, no data item holds its address, and no other file
 * can name it: its labels are numeric or names this file defines and
 * does not export (C file statics, static locals). Such objects are
 * placed automatically, the most referenced per byte first, up to
 * IDATA_AUTO bytes per file (none with -x, or in the libraries, -l).
 *
 * A name ending in "__idata" (<i51code.h>'s IDATA) is placed in idata
 * in every file that names it, exported or not, with no budget; taking
 * its address is an error.
 *
 * Placement: initialised objects go to section .idata, others to .ibss
 * (a lone bss shrinks to the bytes actually accessed: a char is one
 * byte). The platform links .idata at IDATA0 (0x50) and .ibss after it;
 * the startup code copies .idata's initial values from code memory,
 * clears .ibss, and starts the hardware stack above both (libem/start.s).
 * References become MOV direct: the pair "lae X; loi n" is rewritten to
 * loe X (lde X for 4 bytes; for 1 byte a loe marked IDBYTE), and
 * "lae X; sti n" to ste X (sde, or a marked ste), so both code paths
 * see only loe ste ine dee zre lde sde with an idata label.
 */
/* The data label an instruction names, as an object index; -1 if none. */
static long id_find(struct idobj* o, size_t no, struct e_instr* p)
{
	size_t k, i;
	for (k = 0; k < no; k++)
		for (i = o[k].lab; i < o[k].endlab; i++)
			if (p->em_argtype == nof_ptyp ? body[i].em_type == EM_DEFDLB
			        && body[i].em_dlb == p->em_dlb
			    : body[i].em_type == EM_DEFDNAM && !strcmp(body[i].em_dnam, p->em_dnam))
				return (long)k;
	return -1;
}

static arith item_size(struct e_instr* q)
{
	switch (q->em_argtype)
	{
		case ico_ptyp: case uco_ptyp: case fco_ptyp: case str_ptyp:
			return q->em_size;
		default:
			return 2;
	}
}

/* The instruction after body[i] that makes code, skipping ina and exa;
 * -1 if there is none. */
static long ro_next(size_t i)
{
	for (i++; i < nbody; i++)
	{
		if (body[i].em_type == EM_MNEM)
			return (long)i;
		if (body[i].em_type != EM_PSEU
		    || (body[i].em_opcode != ps_ina && body[i].em_opcode != ps_exa))
			return -1;
	}
	return -1;
}

/* For "lae X" at body[i]: the index of the blm n whose source it is
 * ("lae X; <destination>; blm n", the destination one instruction that
 * pushes an address), else -1. */
static long ro_blm(size_t i)
{
	long d = ro_next(i), b;
	if (d < 0)
		return -1;
	switch (body[d].em_opcode)
	{
		case op_lae: case op_lal: case op_lol: case op_loe: case op_lil:
			break;
		default:
			return -1;
	}
	b = ro_next((size_t)d);
	if (b < 0 || body[b].em_opcode != op_blm || body[b].em_argtype != cst_ptyp
	    || body[b].em_cst < 1 || body[b].em_cst >= BLMCODE)
		return -1;
	return b;
}

/* For "lae X" at body[i]: the index of the ads 2 of "lae X; <index>;
 * ads 2", else -1. The index is a short sequence of plain word
 * operations that leaves one word on top of X and never reaches below
 * it. */
static long ro_ads(size_t i)
{
	size_t j;
	int depth = 0, steps = 0;
	for (j = i + 1; j < nbody && steps < 12; j++, steps++)
	{
		struct e_instr* q = &body[j];
		int two;
		if (q->em_type != EM_MNEM)
			return -1;
		two = q->em_argtype == cst_ptyp && q->em_cst == 2;
		switch (q->em_opcode)
		{
			case op_lin: case op_lni: case op_nop:
				continue;
			case op_loc: case op_lol: case op_lil:
				if (q->em_argtype != cst_ptyp)
					return -1;
				depth += 2;
				break;
			case op_loe:
				if (q->em_argtype != nof_ptyp && q->em_argtype != sof_ptyp)
					return -1;
				depth += 2;
				break;
			case op_adi: case op_adu: case op_sbi: case op_sbu: case op_mli: case op_mlu:
			case op_and: case op_ior: case op_xor:
			case op_sli: case op_slu: case op_sri: case op_sru:
				if (!two || depth < 4)
					return -1;
				depth -= 2;
				break;
			case op_ngi: case op_com:
				if (!two || depth < 2)
					return -1;
				break;
			case op_inc: case op_dec: case op_adp:
				if (depth < 2)
					return -1;
				break;
			case op_ads:
				if (!two || depth != 2)
					return -1;
				return (long)j;
			default:
				return -1;
		}
	}
	return -1;
}

/* For "lae X" at body[i]: the index of the loi 1 or 2 of an indexed
 * load "lae X; <index>; ads 2; loi n" (ro_ads), else -1. */
static long ro_index(size_t i)
{
	long j = ro_ads(i);
	if (j >= 0 && (size_t)j + 1 < nbody && body[j + 1].em_type == EM_MNEM
	    && body[j + 1].em_opcode == op_loi && body[j + 1].em_argtype == cst_ptyp
	    && (body[j + 1].em_cst == 1 || body[j + 1].em_cst == 2))
		return j + 1;
	return -1;
}

/* For "lae X" at body[i]: the index of the cal of "loc n; lae X; <fd>;
 * cal $write" (the console's write, mach/i51/libem/mon.s, only reads
 * its buffer), the byte count n in *n; else -1. The buffer may be
 * indexed, "lae X; <index>; ads 2" (ro_ads): within the object (C), *n
 * then 0 (tests/plat/lib/test.c's writehex writes its digits so). */
static int ro_own_write; /* this file defines write: leave it alone */
static long ro_write(size_t i, arith* n)
{
	long d, c;
	if (ro_own_write || i == 0 || body[i - 1].em_type != EM_MNEM
	    || body[i - 1].em_opcode != op_loc || body[i - 1].em_argtype != cst_ptyp
	    || body[i - 1].em_cst < 0)
		return -1;
	*n = body[i - 1].em_cst;
	if ((d = ro_ads(i)) >= 0)
		*n = 0;
	else
		d = (long)i;
	if ((d = ro_next((size_t)d)) < 0 || body[d].em_argtype != cst_ptyp)
		return -1;
	switch (body[d].em_opcode)
	{
		case op_loc: case op_lol: case op_lil:
			break;
		default:
			return -1;
	}
	c = ro_next((size_t)d);
	if (c < 0 || body[c].em_opcode != op_cal || body[c].em_argtype != pro_ptyp
	    || strcmp(body[c].em_pnam, "write") != 0)
		return -1;
	return c;
}

/*
 * Read-only data in code memory (see is_rodata). An object -- labels and
 * data up to the next label, as in idata_scan -- qualifies when
 *  - its labels are numeric, or names this file defines and does not
 *    export (other files cannot name it), none "__code" or "__idata";
 *  - its data is con or rom of plain constants (integers, floating
 *    constants, strings): no bss or hol, no labels or names as items
 *    (case descriptors, pointer tables);
 *  - every reference in this file is loe, lde, "lae; loi 1, 2 or 4",
 *    the source of "lae; <destination>; blm n", an indexed load
 *    "lae; <index>; ads 2; loi 1 or 2" (ro_index), the buffer of a
 *    write (ro_write), or fil (no code), within the object; no data
 *    item holds its address.
 * Nothing then can store into it, take its address beyond those loads,
 * or reach it from another file, so it can live in code memory at its
 * plain address. The loads are rewritten: "lae X; loi n" to loe X (a
 * marked 1-byte loe, IDBYTE) or lde X, a blm from it is marked BLMCODE
 * and an indexed loi ROLOAD, a write becomes __writec (libem/rodata.s);
 * both code paths read it with MOVC. -x (no automatic placement) keeps
 * everything in xdata.
 */
static void rodata_scan(void)
{
	struct idobj* o = NULL;
	size_t no = 0, i, j, k;
	long* lut = NULL;
	long nlut = 0;
	unsigned char* tie; /* tie[k]: objects k and k + 1 go together */

	if (no_auto_idata)
		return;
	for (i = 0; i < nbody; i++)
		if (body[i].em_type == EM_PSEU && body[i].em_opcode == ps_pro
		    && !strcmp(body[i].em_pnam, "write"))
			ro_own_write = 1;
	for (i = 0; i < nbody; i = k)
	{
		struct idobj* b;
		if (body[i].em_type != EM_DEFDLB && body[i].em_type != EM_DEFDNAM)
		{
			k = i + 1;
			continue;
		}
		for (j = i; j < nbody && (body[j].em_type == EM_DEFDLB || body[j].em_type == EM_DEFDNAM); j++)
			;
		for (k = j; k < nbody && body[k].em_type != EM_DEFDLB && body[k].em_type != EM_DEFDNAM; k++)
			;
		o = realloc(o, (no + 1) * sizeof(*o));
		if (!o)
			fatal("out of memory", NULL);
		b = &o[no++];
		memset(b, 0, sizeof(*b));
		b->lab = i;
		b->endlab = j;
		b->end = k;
		for (; j < k; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type != EM_PSEU)
				continue;
			switch (q->em_opcode)
			{
				case ps_rom: case ps_con:
					switch (q->em_argtype)
					{
						case cst_ptyp: case ico_ptyp: case uco_ptyp: case fco_ptyp:
						case str_ptyp:
							b->size += item_size(q);
							break;
						default:
							b->bad = 1; /* an address */
					}
					break;
				case ps_bss: case ps_hol:
					b->bad = 1;
					break;
			}
		}
		if (b->size == 0)
			b->bad = 1;
		for (j = b->lab; j < b->endlab; j++)
		{
			if (body[j].em_type == EM_DEFDLB)
			{
				if (body[j].em_dlb >= nlut)
				{
					long n = nlut ? nlut : 256;
					while (n <= body[j].em_dlb)
						n *= 2;
					lut = realloc(lut, n * sizeof(*lut));
					if (!lut)
						fatal("out of memory", NULL);
					while (nlut < n)
						lut[nlut++] = -1;
				}
				lut[body[j].em_dlb] = (long)(no - 1);
				if (body[j].em_dlb < niddlb && iddlb[body[j].em_dlb])
					b->bad = 1; /* in idata already (idata_scan) */
			}
			else if (idata_suffix(body[j].em_dnam) || idata_name(body[j].em_dnam)
			    || strstr(body[j].em_dnam, "__code"))
				b->bad = 1;
		}
	}

	tie = calloc(no + 1, 1);
	if (!tie)
		fatal("out of memory", NULL);

	/* the references */
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		long k2;
		arith n, off, cnt;
		if (p->em_argtype != nof_ptyp && p->em_argtype != sof_ptyp)
			continue;
		if (p->em_type != EM_MNEM && p->em_type != EM_PSEU)
			continue;
		if (p->em_argtype == nof_ptyp)
			k2 = p->em_dlb >= 0 && p->em_dlb < nlut ? lut[p->em_dlb] : -1;
		else
			k2 = id_find(o, no, p);
		if (k2 < 0)
			continue;
		off = p->em_off;
		n = -1;
		if (p->em_type == EM_PSEU)
		{
			if (p->em_opcode == ps_ina)
				continue;
			/* exa: other files may name it; else an address in data */
		}
		else
			switch (p->em_opcode)
			{
				case op_fil:
					continue;
				case op_loe:
					n = 2;
					break;
				case op_lde:
					n = 4;
					break;
				case op_lae:
				{
					long b;
					if (i + 1 < nbody && body[i + 1].em_type == EM_MNEM
					    && body[i + 1].em_opcode == op_loi
					    && body[i + 1].em_argtype == cst_ptyp
					    && (body[i + 1].em_cst == 1 || body[i + 1].em_cst == 2
					        || body[i + 1].em_cst == 4))
						n = body[i + 1].em_cst;
					else if ((b = ro_blm(i)) >= 0)
						n = body[b].em_cst;
					else if (ro_index(i) >= 0 && off < o[k2].size)
						n = 0; /* indexed: within the object (C) */
					else if (ro_write(i, &cnt) >= 0 && (cnt > 0 || off < o[k2].size))
						n = cnt; /* indexed (cnt 0): as ro_index */
					break;
				}
			}
		if (n >= 0 && off >= 0 && off + n > o[k2].size)
		{
			/* em_opt merges loads of adjacent constants ("lae .5;
			 * lae x; blm 16" over four labels): the objects that
			 * follow without a gap go along, all or none */
			size_t e = (size_t)k2;
			arith reach = o[k2].size;
			while (reach < off + n && e + 1 < no && o[e].end == o[e + 1].lab)
				reach += o[++e].size;
			if (reach < off + n)
				n = -1;
			else
				for (; e > (size_t)k2; e--)
				{
					tie[e - 1] = 1;
					o[e].refs++;
				}
		}
		if (n < 0 || off < 0)
			o[k2].bad = 1;
		else
			o[k2].refs++;
	}
	/* tied objects: one bad, all bad */
	for (k = 1; k < no; k++)
		if (tie[k - 1] && (o[k - 1].bad || o[k].bad))
			o[k - 1].bad = o[k].bad = 1;
	for (k = no; k-- > 1;)
		if (tie[k - 1] && (o[k - 1].bad || o[k].bad))
			o[k - 1].bad = o[k].bad = 1;

	/* mark the labels */
	for (k = 0; k < no; k++)
	{
		if (o[k].bad || !o[k].refs)
			continue;
		for (j = o[k].lab; j < o[k].endlab; j++)
			if (body[j].em_type == EM_DEFDLB)
			{
				long d = body[j].em_dlb;
				if (d >= nrodlb)
				{
					long n = nrodlb ? nrodlb : 256;
					while (n <= d)
						n *= 2;
					rodlb = realloc(rodlb, n);
					if (!rodlb)
						fatal("out of memory", NULL);
					memset(rodlb + nrodlb, 0, n - nrodlb);
					nrodlb = n;
				}
				rodlb[d] = 1;
			}
			else
			{
				ronames = realloc(ronames, (nronames + 1) * sizeof(*ronames));
				if (!ronames)
					fatal("out of memory", NULL);
				ronames[nronames++] = body[j].em_dnam;
			}
	}
	/* rewrite the references */
	for (i = 0; i < nbody; i++)
	{
		struct e_instr *p = &body[i], *q;
		long b;
		arith cnt;
		if (p->em_type != EM_MNEM || p->em_opcode != op_lae || !is_rodata(p))
			continue;
		q = i + 1 < nbody ? &body[i + 1] : NULL;
		if (q && q->em_type == EM_MNEM && q->em_opcode == op_loi && q->em_argtype == cst_ptyp
		    && (q->em_cst == 1 || q->em_cst == 2 || q->em_cst == 4))
		{
			p->em_opcode = q->em_cst == 4 ? op_lde : op_loe;
			if (q->em_cst == 1)
				p->em_off |= IDBYTE;
			q->em_opcode = op_nop;
			q->em_argtype = 0;
		}
		else if ((b = ro_blm(i)) >= 0)
			body[b].em_cst |= BLMCODE;
		else if ((b = ro_index(i)) >= 0)
			body[b].em_off = ROLOAD;
		else if ((b = ro_write(i, &cnt)) >= 0)
			body[b].em_pnam = "__writec"; /* (libem/rodata.s) */
		else
			fatal("rodata: an unexpected reference", NULL);
	}
	free(tie);
	free(o);
	free(lut);
}

static void idata_scan(void)
{
	struct idobj* o = NULL;
	size_t no = 0, i, j, k;
	arith used = 0;
	int auto_ok = !no_auto_idata && !no_window_checks;
	long* lut = NULL; /* numeric label -> object, for speed */
	long nlut = 0;

	/* the objects */
	for (i = 0; i < nbody; i = k)
	{
		struct idobj* b;
		if (body[i].em_type != EM_DEFDLB && body[i].em_type != EM_DEFDNAM)
		{
			k = i + 1;
			continue;
		}
		for (j = i; j < nbody && (body[j].em_type == EM_DEFDLB || body[j].em_type == EM_DEFDNAM); j++)
			;
		for (k = j; k < nbody && body[k].em_type != EM_DEFDLB && body[k].em_type != EM_DEFDNAM; k++)
			;
		o = realloc(o, (no + 1) * sizeof(*o));
		if (!o)
			fatal("out of memory", NULL);
		b = &o[no++];
		memset(b, 0, sizeof(*b));
		b->lab = i;
		b->endlab = j;
		b->end = k;
		for (; j < k; j++)
		{
			struct e_instr* q = &body[j];
			if (q->em_type != EM_PSEU)
				continue;
			switch (q->em_opcode)
			{
				case ps_rom:
					b->bad = 1; /* constants: not variables */
					break;
				case ps_con:
					b->isdata = 1;
					b->size += item_size(q);
					break;
				case ps_bss: case ps_hol:
					if (q->em_argtype == cst_ptyp && q->em_cst == 0)
					{
						b->isbss = 1;
						b->nbss++;
						b->size += bodyhol[j];
					}
					else
					{
						b->isdata = 1;
						b->size += (bodyhol[j] + 1) & ~(arith)1;
					}
					break;
			}
		}
		if (b->isdata && b->isbss)
			b->bad = 1; /* one object, one section */
		if (b->size == 0)
			b->bad = 1;
		for (j = b->lab; j < b->endlab; j++)
		{
			if (body[j].em_type == EM_DEFDLB)
			{
				if (body[j].em_dlb >= nlut)
				{
					long n = nlut ? nlut : 256;
					while (n <= body[j].em_dlb)
						n *= 2;
					lut = realloc(lut, n * sizeof(*lut));
					if (!lut)
						fatal("out of memory", NULL);
					while (nlut < n)
						lut[nlut++] = -1;
				}
				lut[body[j].em_dlb] = (long)(no - 1);
				continue;
			}
			if (idata_suffix(body[j].em_dnam))
				b->explicit_ = 1;

			else if (strstr(body[j].em_dnam, "__code") != NULL)
				b->bad = 1; /* code memory (<i51code.h>) */
		}
	}

	/* the references */
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		long k2;
		arith n = 0, off;
		if (p->em_argtype != nof_ptyp && p->em_argtype != sof_ptyp)
			continue;
		if (p->em_type != EM_MNEM && p->em_type != EM_PSEU)
			continue;
		if (p->em_argtype == nof_ptyp)
			k2 = p->em_dlb >= 0 && p->em_dlb < nlut ? lut[p->em_dlb] : -1;
		else
			k2 = id_find(o, no, p);
		if (k2 < 0)
		{
			/* not defined here: only an explicit name matters */
			if (p->em_argtype == sof_ptyp && idata_suffix(p->em_dnam))
				k2 = -2;
			else
				continue;
		}
		off = p->em_off;
		if (p->em_type == EM_PSEU)
		{
			if (p->em_opcode == ps_ina)
				continue;
			if (p->em_opcode == ps_exa)
			{
				if (k2 >= 0)
					o[k2].bad |= 2; /* exported: other files may point at it */
				continue;
			}
			n = -1; /* an address in data */
		}
		else
			switch (p->em_opcode)
			{
				case op_fil:
					continue;
				case op_loe: case op_ste: case op_ine: case op_dee: case op_zre:
					n = 2;
					break;
				case op_lde: case op_sde:
					n = 4;
					break;
				case op_lae:
					if (i + 1 < nbody && body[i + 1].em_type == EM_MNEM
					    && (body[i + 1].em_opcode == op_loi || body[i + 1].em_opcode == op_sti)
					    && body[i + 1].em_argtype == cst_ptyp
					    && (body[i + 1].em_cst == 1 || body[i + 1].em_cst == 2
					        || body[i + 1].em_cst == 4))
						n = body[i + 1].em_cst;
					else
						n = -1;
					break;
				default:
					n = -1;
			}
		if (k2 == -2)
		{
			if (n < 0 || off < 0)
				fatal("an idata variable has no address: ", p->em_dnam);
			continue;
		}
		if (n < 0 || off < 0 || off + n > o[k2].size)
			o[k2].bad |= 4;
		else
		{
			o[k2].refs++;
			if (off + n > o[k2].extent)
				o[k2].extent = off + n;
		}
	}

	/* the variables inline assembly names by their direct address
	 * ("mov a,_x": em_pc's asm blocks, mes 15) live in idata, as
	 * Turbo51 keeps its variables */
	for (i = 0; i + 1 < nbody; i++)
	{
		const char *t, *e;
		if (body[i].em_type != EM_STARTMES || body[i].em_cst != MS_ASM
		    || body[i + 1].em_type != EM_MESARG || body[i + 1].em_argtype != str_ptyp)
			continue;
		t = body[i + 1].em_string;
		e = t + body[i + 1].em_size;
		for (; t < e; t++)
		{
			const char* w;
			size_t wn;
			if (*t != '_' || (t > body[i + 1].em_string
			    && (isalnum((unsigned char)t[-1]) || t[-1] == '_' || t[-1] == '.')))
				continue;
			w = ++t;
			while (t < e && (isalnum((unsigned char)*t) || *t == '_'))
				t++;
			wn = (size_t)(t - w);
			for (k = 0; k < no; k++)
			{
				for (j = o[k].lab; j < o[k].endlab; j++)
					if (body[j].em_type == EM_DEFDNAM && strlen(body[j].em_dnam) == wn
					    && !strncmp(body[j].em_dnam, w, wn))
						break;
				if (j == o[k].endlab)
					continue;
				/* (an exported one, unless its name says it
				 * lives in idata wherever it is used) */
				if ((o[k].bad & 2) && !idata_suffix(body[j].em_dnam))
					fatal("a variable that inline assembly names is exported (asm can name only the program's own): ",
					    body[j].em_dnam);
				if (o[k].bad & (idata_suffix(body[j].em_dnam) ? ~2 : ~0))
					fatal("a variable that inline assembly names must live in internal RAM, but its address is taken or it is not plain data: ",
					    body[j].em_dnam);
				o[k].explicit_ = 1;
			}
		}
	}

	/* the choice */
	for (k = 0; k < no; k++)
		if (o[k].explicit_)
		{
			if (o[k].bad & 4)
				fatal("an idata variable has no address: ", body[o[k].lab].em_dnam);
			if (o[k].bad & 1)
				fatal("an idata variable must be initialised data or bss: ",
				    body[o[k].lab].em_dnam);
		}
	for (;;)
	{
		long best = -1;
		for (k = 0; k < no; k++)
		{
			struct idobj* b = &o[k];
			if (b->refs < 0 || b->bad || b->explicit_ || !auto_ok || !b->refs)
				continue;
			if (used + b->size > IDATA_AUTO)
				continue;
			/* refs per byte, the larger first */
			if (best < 0 || b->refs * o[best].size > o[best].refs * b->size)
				best = (long)k;
		}
		if (best < 0)
			break;
		o[best].explicit_ = 2;
		used += ID_SHRINK(&o[best]) ? o[best].extent : o[best].size;
		o[best].refs = -1;
	}

	/* mark the labels, rewrite the references */
	for (k = 0; k < no; k++)
	{
		if (!o[k].explicit_)
			continue;
		for (j = o[k].lab; j < o[k].endlab; j++)
			if (body[j].em_type == EM_DEFDLB)
			{
				long d = body[j].em_dlb;
				if (d >= niddlb)
				{
					long n = niddlb ? niddlb : 256;
					while (n <= d)
						n *= 2;
					iddlb = realloc(iddlb, n);
					if (!iddlb)
						fatal("out of memory", NULL);
					memset(iddlb + niddlb, 0, n - niddlb);
					niddlb = n;
				}
				iddlb[d] = 1;
			}
			else
			{
				idnames = realloc(idnames, (nidnames + 1) * sizeof(*idnames));
				if (!idnames)
					fatal("out of memory", NULL);
				idnames[nidnames++] = body[j].em_dnam;
			}
	}
	for (i = 0; i + 1 < nbody; i++)
	{
		struct e_instr *p = &body[i], *q = &body[i + 1];
		if (p->em_type != EM_MNEM || p->em_opcode != op_lae || !is_idata(p))
			continue;
		/* idata_scan checked: loi or sti of 1, 2 or 4 bytes follows */
		if (q->em_opcode == op_loi)
			p->em_opcode = q->em_cst == 4 ? op_lde : op_loe;
		else
			p->em_opcode = q->em_cst == 4 ? op_sde : op_ste;
		if (q->em_cst == 1)
			p->em_off |= IDBYTE;
		q->em_opcode = op_nop;
		q->em_argtype = 0;
	}
	/* the .ibss size of each lone bss object: what is accessed */
	idspace = calloc(no + 1, sizeof(*idspace));
	idspace_lab = calloc(no + 1, sizeof(*idspace_lab));
	if (!idspace || !idspace_lab)
		fatal("out of memory", NULL);
	for (k = 0; k < no; k++)
		if (o[k].explicit_ && ID_SHRINK(&o[k]))
		{
			idspace_lab[nidspace] = o[k].lab;
			idspace[nidspace++] = o[k].extent > 0 ? o[k].extent : o[k].size;
		}
	free(o);
	free(lut);
}

/* Whether data label d is one 4-byte floating rom: its bits in *u. */
static int float_rom(long d, uint32_t* u)
{
	size_t i;
	for (i = 0; i + 2 < nbody; i++)
		if (body[i].em_type == EM_DEFDLB && body[i].em_dlb == d)
		{
			struct e_instr* r = &body[i + 1];
			float f;
			if (r->em_type != EM_PSEU || r->em_opcode != ps_rom || r->em_argtype != fco_ptyp
			    || r->em_size != 4 || body[i + 2].em_type == EM_PSEU
			    && (body[i + 2].em_opcode == ps_rom || body[i + 2].em_opcode == ps_con))
				return 0;
			f = strtof(r->em_string, NULL);
			memcpy(u, &f, 4);
			return 1;
		}
	return 0;
}

/* Whether b addresses n bytes after a (lae or lal, in xdata). */
static int same_place(struct e_instr* a, struct e_instr* b, arith n)
{
	if (a->em_opcode != b->em_opcode || a->em_argtype != b->em_argtype)
		return 0;
	if (a->em_opcode == op_lal)
		return a->em_argtype == cst_ptyp && b->em_cst == a->em_cst + n;
	if (a->em_opcode != op_lae || ((a->em_off | b->em_off) & IDBYTE))
		return 0;
	if (a->em_argtype == nof_ptyp)
		return a->em_dlb == b->em_dlb && b->em_off == a->em_off + n;
	if (a->em_argtype == sof_ptyp)
		return !strcmp(a->em_dnam, b->em_dnam) && b->em_off == a->em_off + n;
	return 0;
}

/* "lae S; lal D; blm n; lae S+n; loi 1; lal D+n; sti 1" (an array of
 * odd size initialised from a string): one blm n+1. Before the scans
 * that rewrite loads (idata_scan, rodata_scan). */
static void merge_odd_copies(void)
{
	size_t i;
	for (i = 0; i + 6 < nbody; i++)
	{
		struct e_instr* q = &body[i];
		int k;
		for (k = 0; k < 7 && q[k].em_type == EM_MNEM; k++)
			;
		if (k < 7 || q[0].em_opcode != op_lae || q[2].em_opcode != op_blm
		    || q[2].em_argtype != cst_ptyp || q[3].em_opcode != op_lae
		    || q[4].em_opcode != op_loi || q[4].em_argtype != cst_ptyp || q[4].em_cst != 1
		    || q[6].em_opcode != op_sti || q[6].em_argtype != cst_ptyp || q[6].em_cst != 1
		    || q[1].em_opcode != q[5].em_opcode
		    || !same_place(&q[0], &q[3], q[2].em_cst) || !same_place(&q[1], &q[5], q[2].em_cst))
			continue;
		q[2].em_cst++;
		for (k = 3; k < 7; k++)
			q[k].em_opcode = op_nop, q[k].em_argtype = 0;
	}
}

static void analyse(void)
{
	size_t i, j;
	char** banned = NULL; /* exported, address taken, or called otherwise */
	size_t nbanned = 0;
	struct { const char* name; arith asp; }* calls = NULL;
	size_t ncalls = 0;

	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type == EM_PSEU && p->em_opcode == ps_pro)
		{
			for (j = i; j < nbody; j++)
				if (body[j].em_type == EM_PSEU && body[j].em_opcode == ps_end)
					break;
			procs = realloc(procs, (nprocs + 1) * sizeof(*procs));
			if (!procs || j == nbody)
				fatal("bad procedure", p->em_pnam);
			procs[nprocs].name = p->em_pnam;
			procs[nprocs].from = i;
			procs[nprocs].to = j + 1;
			procs[nprocs].nlocals = p->em_nlocals != -1 ? p->em_nlocals : body[j].em_cst;
			procs[nprocs].leaf = is_leaf(i, j + 1, procs[nprocs].nlocals);
			procs[nprocs].leafn = leafn;
			procs[nprocs].leafa = leafa;
			procs[nprocs].regarg = 0;
			procs[nprocs].light = 0;
			procs[nprocs].bare = 0;
			procs[nprocs].exp = 0;
			procs[nprocs].taken = 0;
			procs[nprocs].rkind = RK_NONE;
			procs[nprocs].rn = 0;
			nprocs++;
		}
		else if ((p->em_type == EM_MNEM || p->em_type == EM_PSEU)
		    && p->em_argtype == pro_ptyp && p->em_pnam)
		{
			int ok = 0;
			if (p->em_type == EM_MNEM && p->em_opcode == op_cal)
			{
				arith asp = -1;
				/* the next instruction with code must be an asp */
				for (j = i + 1; j < nbody; j++)
				{
					struct e_instr* q = &body[j];
					if (q->em_type != EM_MNEM)
						break;
					if (q->em_opcode == op_lin || q->em_opcode == op_lni
					    || q->em_opcode == op_nop || q->em_opcode == op_fil)
						continue;
					if (q->em_opcode == op_asp && q->em_argtype == cst_ptyp)
						asp = q->em_cst;
					break;
				}
				ok = asp > 0;
				calls = realloc(calls, (ncalls + 1) * sizeof(*calls));
				if (!calls)
					fatal("out of memory", NULL);
				calls[ncalls].name = p->em_pnam;
				calls[ncalls].asp = asp;
				ncalls++;
			}
			else if (p->em_type == EM_PSEU && p->em_opcode == ps_inp)
				ok = 1; /* a declaration */
			if (!ok)
			{
				banned = realloc(banned, (nbanned + 1) * sizeof(*banned));
				if (!banned)
					fatal("out of memory", NULL);
				banned[nbanned++] = p->em_pnam;
			}
		}
	}
	/* long compares against a nonzero constant before a branch: ra.h
	 * inlines them while they cost less than linking .cms4 */
	for (i = 1; i + 1 < nbody; i++)
		if (body[i].em_type == EM_MNEM && body[i].em_opcode == op_cms
		    && body[i].em_argtype == cst_ptyp && body[i].em_cst == 4
		    && body[i - 1].em_type == EM_MNEM && body[i - 1].em_opcode == op_ldc
		    && body[i - 1].em_argtype == cst_ptyp && body[i - 1].em_cst != 0
		    && body[i + 1].em_type == EM_MNEM
		    && (body[i + 1].em_opcode == op_zeq || body[i + 1].em_opcode == op_zne))
			cms4_sites++;
	/* "lde F; cmf 4; zeq/zne" against a float constant F (a lone rom):
	 * equal is the same bits, unless F is 0 (then +0 and -0 both are:
	 * ldc 0 for ra.h's cmf, always) or a NaN or infinite (left alone).
	 * The nonzero ones only if then no cmf is left in the file and ra.h
	 * inlines every compare (else .cmf4 is linked anyway). */
	{
		int pass, fsites = 0, other = 0;
		for (pass = 0; pass < 2; pass++)
			for (i = 0; i < nbody; i++)
			{
				struct e_instr* q = &body[i];
				uint32_t u;
				if (q[0].em_type != EM_MNEM || q[0].em_opcode != op_cmf)
					continue;
				if (i == 0 || i + 1 >= nbody || q[-1].em_type != EM_MNEM
				    || q[-1].em_opcode != op_lde || q[-1].em_argtype != nof_ptyp
				    || q[-1].em_off != 0 || q[0].em_argtype != cst_ptyp || q[0].em_cst != 4
				    || q[1].em_type != EM_MNEM
				    || (q[1].em_opcode != op_zeq && q[1].em_opcode != op_zne)
				    || !float_rom(q[-1].em_dlb, &u) || (u & 0x7f800000UL) == 0x7f800000UL)
				{
					other += pass == 0;
					continue;
				}
				if (pass == 0)
				{
					if (u & 0x7fffffffUL)
						fsites++;
					continue;
				}
				if ((u & 0x7fffffffUL) && (other || cms4_sites + fsites > CMS4_INLINE))
					continue;
				q[-1].em_opcode = op_ldc;
				q[-1].em_argtype = cst_ptyp;
				q[-1].em_cst = (u & 0x7fffffffUL) ? (arith)(int32_t)u : 0;
				if (u & 0x7fffffffUL)
					q[0].em_opcode = op_cms;
			}
		if (!other && cms4_sites + fsites <= CMS4_INLINE)
			cms4_sites += fsites;
	}
	for (i = 0; i < nbody; i++)
		if (body[i].em_argtype == pro_ptyp && body[i].em_pnam
		    && ((body[i].em_type == EM_MNEM && body[i].em_opcode != op_cal)
		    || (body[i].em_type == EM_PSEU && body[i].em_opcode != ps_exp
		    && body[i].em_opcode != ps_inp && body[i].em_opcode != ps_pro
		    && body[i].em_opcode != ps_end)))
		{
			struct proc* f = find_proc(body[i].em_pnam);
			if (f)
				f->taken = 1; /* (lpi, or data: con, rom) */
		}
	for (i = 0; i < nbody; i++)
		if (body[i].em_type == EM_PSEU && body[i].em_opcode == ps_exp
		    && body[i].em_argtype == pro_ptyp)
		{
			struct proc* f = find_proc(body[i].em_pnam);
			if (f)
				f->exp = 1;
		}
	for (i = 0; i < nprocs; i++)
	{
		struct proc* f = &procs[i];
		f->regarg = f->leaf && (f->leafa == 2 || f->leafa == 4);
		for (j = 0; f->regarg && j < nbanned; j++)
			if (!strcmp(banned[j], f->name))
				f->regarg = 0;
		/* every call must drop exactly the arguments the leaf takes */
		for (j = 0; f->regarg && j < ncalls; j++)
			if (!strcmp(calls[j].name, f->name) && calls[j].asp != f->leafa)
				f->regarg = 0;
	}
	free(banned);
	free(calls);
}

#include "fold.h" /* constant folding */
#include "ovl.h"  /* static frames */
#include "case.h" /* case jumps inline */
#include "ra.h"  /* the second code path */
#include "dgc.h" /* data items for led's gc */

/* Whether the blm at p copies from a data label (lae) to a local (lal)
 * or to another label: areas that cannot overlap, which .blmf copies
 * forwards without .blm's test (and its backward loop). */
static int blm_forward(struct e_instr* p)
{
	long i = (long)(p - body), d, s;
	struct e_instr *src, *dst;
	if (i <= 0 || (size_t)i >= nbody || (d = fold_prev(i)) < 0 || (s = fold_prev(d)) < 0)
		return 0;
	src = &body[s];
	dst = &body[d];
	if (src->em_opcode != op_lae || (src->em_argtype != nof_ptyp && src->em_argtype != sof_ptyp))
		return 0;
	if (dst->em_opcode == op_lal)
		return 1;
	if (dst->em_opcode != op_lae || (dst->em_argtype != nof_ptyp && dst->em_argtype != sof_ptyp))
		return 0;
	if (dst->em_argtype != src->em_argtype)
		return 1;
	if (src->em_argtype == nof_ptyp)
		return dst->em_dlb != src->em_dlb;
	return strcmp(dst->em_dnam, src->em_dnam) != 0;
}

/* After the frame variant of procs[k] (ovl.h): the end marker and the
 * blocks' sizes. */
static void ovl_end(size_t k)
{
	if (!ovls[k].copy)
		return;
	section(0);
	if (procs[k].rkind == RK_VAR)
		/* the frame variant's register entry (led moves .R2_/.R4_/.R6_ here) */
		emitf(".OR_%s:\n\tlcall .rfrm%d\n\tljmp .OF_%s\n", procs[k].name, procs[k].rn,
		    procs[k].name);
	emitf(".OE_%s:\n.OX_%s = %ld\n.OI_%s = %ld\n", procs[k].name, procs[k].name,
	    (long)ovls[k].xsize, procs[k].name, (long)ovls[k].isize);
	ovl_second = 0;
}

/* "lde X; dup 4; cmf 4" (em_opt's form of "x == x") loads X twice:
 * a reload costs less than the runtime's .dup4, which links the block
 * copy (M3.19). Not for ldl, whose reload goes through the frame. */
static void dup_reload(void)
{
	size_t i;
	for (i = 0; i < nbody; i++)
	{
		struct e_instr* p = &body[i];
		struct e_instr* q;
		if (p->em_type != EM_MNEM || p->em_opcode != op_lde
		    || (p->em_argtype != nof_ptyp && p->em_argtype != sof_ptyp))
			continue;
		q = case_next(i);
		if (q && q->em_type == EM_MNEM && q->em_opcode == op_dup && q->em_argtype == cst_ptyp
		    && q->em_cst == 4)
		{
			/* only before a compare: a kept copy ("dup 4; sde y") is
			 * cheaper with .dup4 where that is linked anyway */
			struct e_instr* c = case_next((size_t)(q - body));
			if (c && c->em_type == EM_MNEM && (c->em_opcode == op_cmf
			    || c->em_opcode == op_cmi || c->em_opcode == op_cmu))
				*q = *p;
		}
	}
}

/* Argument bytes the body of procs[k] reads (its positive local
 * offsets), and in *lal whether it takes an argument's address. */
static arith arg_bytes(struct proc* f, int* lal)
{
	size_t i;
	arith n = 0, s;
	*lal = 0;
	for (i = f->from; i < f->to; i++)
	{
		struct e_instr* p = &body[i];
		if (p->em_type != EM_MNEM || p->em_argtype != cst_ptyp)
			continue;
		switch (p->em_opcode)
		{
			case op_lol: case op_stl: case op_inl: case op_del: case op_zrl:
			case op_lil: case op_sil:
				s = 2;
				break;
			case op_ldl: case op_sdl:
				s = 4;
				break;
			case op_lal:
				s = 1;
				if (p->em_cst >= 0)
					*lal = 1;
				break;
			case op_lor: case op_str:
				if (p->em_cst != 2) /* (2: the heap pointer) */
					*lal = 1; /* LB or SP in the open: the arguments as pushed */
				continue;
			default:
				continue;
		}
		if (p->em_cst >= 0 && p->em_cst + s > n)
			n = p->em_cst + s;
	}
	return n;
}

/* The register entry of each exported procedure (M3.24), before any is
 * emitted: callers in the file must know. */
static void rkind_plan(size_t np)
{
	size_t i, k;
	int nested = 0; /* lxl/lxa/lpb/dch: a frame read from elsewhere */
	for (i = 0; i < nbody; i++)
		if (body[i].em_type == EM_MNEM && (body[i].em_opcode == op_lxl
		    || body[i].em_opcode == op_lxa || body[i].em_opcode == op_lpb
		    || body[i].em_opcode == op_dch))
			nested = 1;
	for (k = 0; k < np; k++)
	{
		struct proc* f = &procs[k];
		int lal;
		arith n;
		f->rkind = RK_NONE;
		if (!f->exp || rcall_excluded(f->name))
			continue;
		n = arg_bytes(f, &lal);
		if (ra_ok(k) && !ovls[k].copy && (f->leaf || f->light)
		    && (f->leafa == 2 || f->leafa == 4 || (f->leafa == 6 && rargs_on() >= 2)))
		{
			f->rkind = RK_NATIVE;
			f->rn = (int)f->leafa;
		}
		else if (n == 0 && !lal && !nested)
			f->rkind = RK_ALIAS;
		else if (ovls[k].copy && !lal && (n == 2 || n == 4 || (n == 6 && rargs_on() >= 2))
		    && ovls[ovls[k].copy].nargs == n && !ovls[ovls[k].copy].argsp)
		{
			f->rkind = RK_VAR;
			f->rn = (int)n;
		}
		else
		{
			f->rkind = RK_FRM;
			f->rn = n <= 2 && !lal ? 2 : 4;
		}
	}
}

static void emit_all(void)
{
	size_t i, k = 0, n = nbody, np = nprocs;

	dup_reload();
	case_scan(); /* before ovl_plan appends to body */
	ra_analyse();
	ovl_plan(); /* appends the static variants to body and procs */
	rkind_plan(np);
	for (i = 0; i < n; i++)
	{
		if (k < np && i == procs[k].from)
		{
			ovl_unit();
			if (ovls[k].copy)
			{
				/* the static variant, then the frame variant */
				leaf = regarg = 0;
				ra_emit(ovls[k].copy);
				section(0);
				emitf(".OF_%s:\n", procs[k].name);
				ovl_second = 1;
			}
			leaf = procs[k].leaf;
			leafn = procs[k].leafn;
			leafa = procs[k].leafa;
			regarg = procs[k].regarg || procs[k].rkind == RK_NATIVE;
			leafsp = leaf && !ovl_balanced(&procs[k]);
			if (ra_ok(k))
			{
				ra_emit(k);
				ovl_end(k);
				i = procs[k].to - 1;
				leaf = regarg = 0;
				k++;
				continue;
			}
		}
		EM_holsize = bodyhol[i];
		dispatch(&body[i]);
		if (k < np && i + 1 == procs[k].to)
		{
			ovl_end(k);
			leaf = regarg = 0;
			k++;
		}
	}
}

/*
 * A last pass over the file's text: repeated code moves into thunks at
 * the end of the file, called where it was.
 *
 * Call thunks. A call with the EM convention ends "lcall .pushd; lcall
 * _f; lcall .asp2": the last argument pushed from DPTR, the call, and
 * the arguments dropped, 9 bytes; often the pushes before are of
 * constants, "mov dptr,#k; lcall .pushd". Where a file has two or more
 * calls that end alike -- the same procedure, asp (2, 4 or 6) and a run
 * of such pushes and constant loads before the call -- each call becomes
 * "lcall .Tn" (3 bytes) and the thunk ".Tn:" does that run, "lcall _f"
 * and "ljmp .asp2". Each call takes the run that saves the most over the
 * file. The thunk's return address stays on the hardware stack while _f
 * runs, so a procedure's calls of itself keep the long form (recursion
 * would need twice the hardware stack), and so do calls of setjmp, which
 * longjmp returns from into the caller's frame.
 *
 * Outlining. Then a straight run of instructions that occurs twice or
 * more, saving bytes, becomes "lcall .Tn" and a thunk ending in RET; the
 * longest runs first. Not in a run: labels, branches, jumps, RET, PUSH
 * and POP, and calls of procedures (as above) and of the runtime
 * routines that read the hardware stack (.pro, .prop, .isave,
 * .R6___setjmp). The line labels of -Gline do not end a run: they stay
 * where the run's call is, so the code does not depend on them.
 */
#define TAIL 8 /* lines of pushes and loads (3 bytes each) a thunk may take */
/*
 * A procedure with two variants (ovl.h) keeps one when linked: a run in
 * both only is one occurrence, not two. So occurrences count apart for
 * the static variants (and the code outside variants) and for the frame
 * variants (and the code outside); a thunk replaces the occurrences of
 * the side(s) where it pays: led deletes it with the variants that call
 * it if those go.
 */
#define WC 0 /* outside the variants */
#define WS 1
#define WF 2
#define RUN 18 /* longest run outlined */

struct asmtext {
	char** ln;    /* the lines, without the line labels */
	char** lab;   /* lab[i]: the line labels before ln[i], or NULL */
	int* rep;     /* 0: keep ln[i]; -1: drop it; n > 0: lcall .Tn here */
	int* runend;  /* with rep[i] > 0: the last line replaced */
	char* world;  /* ln[i] is in a static variant (WS), a frame one (WF), or neither */
	char* loop;   /* ln[i] lies between a label and a jump back to it */
	size_t n;
	/* .Tn: ln[from..to], then jump (or RET); or with in > 0, a label
	 * in .T<in> before its line from */
	struct thunk { size_t from, to; const char* jump; int in, wm; } *t; /* wm: the worlds that call it */
	int nt;
};

static int tail_line(const char* l)
{
	return !strcmp(l, "\tlcall .pushd") || !strcmp(l, "\tlcall .pushab")
	    || !strncmp(l, "\tmov dptr,#", 11);
}

/* Lines a and b alike for n lines from there? */
static int same_lines(char** ln, size_t a, size_t b, size_t n)
{
	size_t i;
	for (i = 0; i < n; i++)
		if (strcmp(ln[a + i], ln[b + i]))
			return 0;
	return 1;
}

static unsigned long lines_hash(char** ln, size_t a, size_t n)
{
	unsigned long h = 2166136261UL;
	size_t i;
	const char* c;
	for (i = 0; i < n; i++)
		for (c = ln[a + i]; ; c++)
		{
			h = (h ^ (unsigned char)*c) * 16777619UL;
			if (!*c)
				break;
		}
	return h;
}

/* Replace lines from..to by a call of thunk n. */
static void use_thunk(struct asmtext* x, size_t from, size_t to, int n)
{
	size_t i;
	for (i = from; i <= to; i++)
		x->rep[i] = -1;
	x->rep[from] = n;
	x->runend[from] = (int)to;
	x->t[n - 1].wm |= 1 << x->world[from];
}

static int new_thunk(struct asmtext* x, size_t from, size_t to, const char* jump)
{
	x->t = realloc(x->t, (x->nt + 1) * sizeof *x->t);
	if (!x->t)
		fatal("out of memory", NULL);
	x->t[x->nt].from = from;
	x->t[x->nt].to = to;
	x->t[x->nt].jump = jump;
	x->t[x->nt].in = 0;
	x->t[x->nt].wm = 0;
	return ++x->nt;
}

static void call_thunks(struct asmtext* x)
{
	struct site { size_t at; int tail, thunk, key[TAIL + 1]; } *st;
	struct tkey { size_t site; int tail; long count[3]; } *key;
	char** ln = x->ln;
	int* table; /* hash -> key + 1 */
	const char* cur = "";
	size_t n = x->n, i, calls = 1, curlen = 0, ns = 0, nk = 0, nh, j;
	int text_sect = 1, t, thunk;

	for (i = 0; i < n; i++)
		calls += !strncmp(ln[i], "\tlcall _", 8);
	nh = 2 * calls * (TAIL + 1);
	st = malloc(calls * sizeof *st);
	key = malloc(calls * (TAIL + 1) * sizeof *key);
	table = calloc(nh, sizeof *table);
	if (!st || !key || !table)
		fatal("out of memory", NULL);
	/* the calls, how far back each could start its thunk, and the runs
	 * (keys) that end them */
	for (i = 0; i + 1 < n; i++)
	{
		size_t len = strlen(ln[i]);
		if (!strncmp(ln[i], ".sect ", 6))
			text_sect = !strcmp(ln[i], ".sect .text");
		if (!text_sect)
			continue;
		if (ln[i][0] == '_' && len > 1 && ln[i][len - 1] == ':')
		{
			cur = ln[i]; /* the procedure (or data) being emitted */
			curlen = len - 1;
			continue;
		}
		if (strncmp(ln[i], "\tlcall _", 8)
		    || (strlen(ln[i] + 7) == curlen && !strncmp(ln[i] + 7, cur, curlen))
		    || strstr(ln[i], "setjmp") || (strcmp(ln[i + 1], "\tlcall .asp2")
		    && strcmp(ln[i + 1], "\tlcall .asp4") && strcmp(ln[i + 1], "\tlcall .asp6")))
			continue;
		st[ns].at = i;
		st[ns].thunk = 0;
		for (t = 0; t < TAIL && (size_t)t < i && tail_line(ln[i - t - 1])
		    && (!ns || i - t - 1 > st[ns - 1].at + 1); t++)
			;
		st[ns].tail = t;
		for (t = 0; t <= st[ns].tail; t++)
		{
			size_t h = lines_hash(ln, i - t, t + 2) % nh;
			while (table[h] && !(key[table[h] - 1].tail == t
			    && same_lines(ln, st[key[table[h] - 1].site].at - t, i - t, t + 2)))
				h = (h + 1) % nh;
			if (!table[h])
			{
				key[nk].site = ns;
				key[nk].tail = t;
				key[nk].count[WC] = key[nk].count[WS] = key[nk].count[WF] = 0;
				table[h] = (int)++nk;
			}
			st[ns].key[t] = table[h] - 1;
			key[table[h] - 1].count[(int)x->world[i]]++;
		}
		ns++;
	}
	/* the most saving key first: its calls save run + 3 bytes each, the
	 * thunk costs run + 6 */
	for (;;)
	{
		long best = 0, gain;
		size_t bk = 0;
		int w, ok[3];
		for (j = 0; j < nk; j++)
			for (w = WS; w <= WF; w++)
			{
				long c = key[j].count[WC] + key[j].count[w];
				gain = c * (3 * key[j].tail + 3) - (3 * key[j].tail + 6);
				if (c >= 2 && gain > best)
				{
					best = gain;
					bk = j;
				}
			}
		if (!best)
			break;
		for (w = WS; w <= WF; w++)
		{
			long c = key[bk].count[WC] + key[bk].count[w];
			ok[w] = c >= 2 && c * (3 * key[bk].tail + 3) - (3 * key[bk].tail + 6) > 0;
		}
		ok[WC] = 1;
		/* the thunk is a copy of the first site's run it replaces */
		for (i = 0; i < ns; i++)
			if (!st[i].thunk && st[i].tail >= key[bk].tail && st[i].key[key[bk].tail] == (int)bk
			    && ok[(int)x->world[st[i].at]])
				break;
		if (i == ns)
			break; /* (cannot be: the counts are of such sites) */
		i = st[i].at;
		thunk = new_thunk(x, i - key[bk].tail, i, ln[i + 1] + 7);
		for (i = 0; i < ns; i++)
			if (!st[i].thunk && st[i].tail >= key[bk].tail && st[i].key[key[bk].tail] == (int)bk
			    && ok[(int)x->world[st[i].at]])
			{
				for (t = 0; t <= st[i].tail; t++)
					key[st[i].key[t]].count[(int)x->world[st[i].at]]--;
				st[i].thunk = thunk;
				use_thunk(x, st[i].at - key[bk].tail, st[i].at + 1, thunk);
			}
	}
	free(st);
	free(key);
	free(table);
}

/* Bytes of an instruction that may be outlined, else 0. */
static int run_bytes(const char* l)
{
	char op[8], a[64], b[64];
	int k;
	if (l[0] != '\t' || l[1] == '.' || strstr(l, "@a+pc"))
		return 0;
	k = sscanf(l, "\t%7s %63[^,],%63s", op, a, b);
	if (k < 1)
		return 0;
	if (!strcmp(op, "lcall"))
		return a[0] == '.' && strncmp(a, ".rfrm", 5) && strcmp(a, ".pro") && strcmp(a, ".prop") && strcmp(a, ".isave")
		    && strncmp(a, ".T", 2) && strcmp(a, ".cai") && strcmp(a, ".calldptr")
		    && !strstr(a, "setjmp") ? 3 : 0; /* .R6___setjmp: the caller's SP */
	if (op[0] == 'j' || strstr(op, "jmp") || !strcmp(op, "cjne") || !strcmp(op, "djnz")
	    || !strncmp(op, "ret", 3) || !strcmp(op, "push") || !strcmp(op, "pop")
	    || !strcmp(op, "acall"))
		return 0;
	if (k == 1)
		return 1;
#define REG(s) ((s[0] == 'r' && s[1] >= '0' && s[1] <= '7' && !s[2]) || !strcmp(s, "@r0") \
    || !strcmp(s, "@r1"))
	if (!strcmp(op, "mov") && !strcmp(a, "dptr"))
		return 3;
	if (!strcmp(op, "movx") || !strcmp(op, "movc") || !strcmp(op, "mul") || !strcmp(op, "div")
	    || !strcmp(op, "xchd"))
		return 1;
	if (!strcmp(op, "mov") && (!strcmp(a, "c") || !strcmp(b, "c")))
		return 2;
	if (k == 2)
	{
		/* inc, dec, clr, setb, cpl, swap, rlc, ... */
		if (!strcmp(a, "a") || !strcmp(a, "c") || !strcmp(a, "dptr") || REG(a))
			return 1;
		return 2;
	}
	if (!strcmp(a, "a") || REG(a))
		return REG(b) || !strcmp(b, "a") ? 1 : 2;
	if (!strcmp(op, "mov"))
		return REG(b) || !strcmp(b, "a") || !strcmp(b, "c") ? 2 : 3;
	return b[0] == '#' ? 3 : 2; /* orl direct,#; anl direct,a */
#undef REG
}

/* Lines from..from+w-1 are all still outlinable. */
static int run_free(const int* by, size_t from, size_t w)
{
	size_t k;
	for (k = 0; k < w; k++)
		if (!by[from + k])
			return 0;
	return 1;
}

static void outline(struct asmtext* x)
{
	char** ln = x->ln;
	size_t n = x->n, i, k, w, nh = 2 * x->n + 1, nk;
	int* by = malloc(n * sizeof *by);
	size_t* table = malloc(nh * sizeof *table); /* hash -> key + 1 */
	size_t* first = malloc(n * sizeof *first);  /* key -> its first window */
	size_t* next = malloc(n * sizeof *next);    /* window -> the next alike + 1 */
	size_t* last = malloc(n * sizeof *last);    /* key -> its last window */
	long* bytes = malloc(n * sizeof *bytes);    /* key -> bytes of a window */
	int text_sect = 1;

	if (!by || !table || !first || !next || !last || !bytes)
		fatal("out of memory", NULL);
	for (i = 0; i < n; i++)
	{
		if (!strncmp(ln[i], ".sect ", 6))
			text_sect = !strcmp(ln[i], ".sect .text");
		by[i] = text_sect && !x->rep[i] && !x->loop[i] ? run_bytes(ln[i]) : 0;
	}
	/* the longest windows first; alike windows are one key */
	for (w = RUN; w >= 2; w--)
	{
		for (k = 0; k < nh; k++)
			table[k] = 0;
		nk = 0;
		for (i = 0; i + w <= n; i++)
		{
			size_t h;
			long b = 0;
			next[i] = 0;
			if (!run_free(by, i, w))
				continue;
			/* a register-argument call (M3.24) only last, where the
			 * thunk jumps to it: no return address under the callee */
			for (k = 0; k + 1 < w && !(!strncmp(ln[i + k], "\tlcall .R", 9)
			    && (ln[i + k][9] == '2' || ln[i + k][9] == '4') && ln[i + k][10] == '_'); k++)
				;
			if (k + 1 < w)
				continue;
			for (k = 0; k < w; k++)
				b += by[i + k];
			if (b <= 4)
				continue;
			h = lines_hash(ln, i, w) % nh;
			while (table[h] && !same_lines(ln, first[table[h] - 1], i, w))
				h = (h + 1) % nh;
			if (!table[h])
			{
				first[nk] = last[nk] = i;
				bytes[nk] = b;
				table[h] = ++nk;
			}
			else
			{
				next[last[table[h] - 1]] = i + 1;
				last[table[h] - 1] = i;
			}
		}
		for (k = 0; k < nk; k++)
		{
			long count = 0;
			size_t end = 0;
			int thunk, in = 0, j, ok[3];
			/* the windows still free that do not overlap, by side
			 * (WS, WF), each with the code outside the variants */
			{
				long c[3] = { 0, 0, 0 };
				int v, wm = 0;
				for (i = first[k] + 1; i; i = next[i - 1])
					if (i - 1 >= end && run_free(by, i - 1, w))
					{
						c[(int)x->world[i - 1]]++;
						wm |= 1 << x->world[i - 1];
						end = i - 1 + w;
					}
				/* the end of a longer thunk: a label in it costs
				 * nothing -- if that thunk stays whenever these
				 * callers do: led keeps or drops a thunk whole, and
				 * a frame variant's thunk may call frame routines
				 * a static variant does not link (M3.19) */
				for (j = 0; j < x->nt && !in; j++)
					if (!x->t[j].jump && !x->t[j].in && x->t[j].to - x->t[j].from + 1 > w
					    && ((x->t[j].wm & (1 << WC)) || !(wm & ~x->t[j].wm))
					    && same_lines(ln, x->t[j].to + 1 - w, first[k], w))
						in = j + 1;
				ok[WC] = 0;
				for (v = WS; v <= WF; v++)
				{
					count = c[WC] + c[v];
					ok[v] = in ? count >= 1 : count >= 2 && count * (bytes[k] - 3) - (bytes[k] + 1) > 0;
					ok[WC] |= ok[v];
				}
				if (!ok[WC])
					continue;
			}
			thunk = 0;
			if (in)
			{
				thunk = new_thunk(x, x->t[in - 1].to + 1 - w, x->t[in - 1].to, NULL);
				x->t[thunk - 1].in = in;
			}
			end = 0;
			for (i = first[k] + 1; i; i = next[i - 1])
				if (i - 1 >= end && run_free(by, i - 1, w) && ok[(int)x->world[i - 1]])
				{
					size_t q;
					if (!thunk)
						thunk = new_thunk(x, i - 1, i - 2 + w, NULL);
					use_thunk(x, i - 1, i - 2 + w, thunk);
					for (q = i - 1; q < i - 1 + w; q++)
						by[q] = 0;
					end = i - 1 + w;
				}
		}
	}
	free(by);
	free(table);
	free(first);
	free(next);
	free(last);
	free(bytes);
}

/*
 * Short loops: the lines from a label to a jump back to it, at most
 * LOOPLINES lines. Outlining leaves them alone: a call and a return in
 * a tight loop cost every pass four cycles for the bytes saved once
 * (longer loops keep their thunks: there the bytes win).
 */
#define LOOPLINES 30
static void mark_loops(struct asmtext* x)
{
	size_t j, i, k, len;
	for (j = 0; j < x->n; j++)
	{
		const char* l = x->ln[j];
		const char* tg;
		if (l[0] != '\t' || !(l[1] == 'j' || !strncmp(l, "\tsjmp", 5) || !strncmp(l, "\tljmp", 5)
		    || !strncmp(l, "\tcjne", 5) || !strncmp(l, "\tdjnz", 5)) || !strncmp(l, "\tjmp", 4))
			continue;
		tg = strrchr(l, ',');
		tg = tg ? tg + 1 : strchr(l + 1, ' ');
		if (!tg)
			continue;
		while (*tg == ' ')
			tg++;
		len = strlen(tg);
		for (i = j; i-- > 0;)
		{
			const char* m = x->ln[i];
			if (m[0] == '_' || !strncmp(m, ".sect", 5))
				break; /* not in this procedure: no loop */
			if (!strncmp(m, tg, len) && m[len] == ':')
			{
				if (j - i > LOOPLINES)
					break;
				for (k = i; k <= j; k++)
					x->loop[k] = 1;
				break;
			}
		}
	}
}

static void emit_thunked(char* text)
{
	struct asmtext x;
	char* s;
	size_t cap = 1, i, j;
	int k;
	const char* peep = getenv("I51_PEEP");

	memset(&x, 0, sizeof x);
	for (s = text; *s; s++)
		cap += *s == '\n';
	x.ln = malloc(cap * sizeof *x.ln);
	x.lab = calloc(cap, sizeof *x.lab);
	x.rep = calloc(cap, sizeof *x.rep);
	x.runend = calloc(cap, sizeof *x.runend);
	x.world = calloc(cap, 1);
	x.loop = calloc(cap, 1);
	if (!x.ln || !x.lab || !x.rep || !x.runend || !x.world || !x.loop)
		fatal("out of memory", NULL);
	/* the lines; line labels go with the line after them */
	for (s = text; *s;)
	{
		char* e = strchr(s, '\n');
		if (!strncmp(s, ".Ll", 3))
		{
			x.lab[x.n] = s; /* a run of them is one string */
			while (e && !strncmp(e + 1, ".Ll", 3))
				e = strchr(e + 1, '\n');
		}
		else
			x.ln[x.n++] = s;
		if (!e)
			break;
		*e = 0;
		s = e + 1;
	}
	{
		int w = WC; /* the variants (ovl.h) */
		for (i = 0; i < x.n; i++)
		{
			if (!strncmp(x.ln[i], ".OS_", 4))
				w = WS;
			else if (!strncmp(x.ln[i], ".OF_", 4))
				w = WF;
			else if (!strncmp(x.ln[i], ".OE_", 4))
				w = WC;
			x.world[i] = (char)w;
		}
	}
	mark_loops(&x);
	if (!peep || atoi(peep))
	{
		call_thunks(&x);
		outline(&x);
	}
	for (i = 0; i < x.n; i++)
	{
		if (x.rep[i] > 0)
		{
			/* the line labels of the lines replaced, then the call */
			for (j = i; j <= (size_t)x.runend[i]; j++)
				if (x.lab[j])
					emitf("%s\n", x.lab[j]);
			/* lcall .T<n>; ret: a tail jump (a thunk returns for us,
			 * and no code there depends on the hardware SP) */
			j = (size_t)x.runend[i] + 1;
			if (j < x.n && !x.rep[j] && !x.lab[j] && !strcmp(x.ln[j], "\tret"))
			{
				emitf("\tljmp .T%d\n", x.rep[i]);
				x.rep[j] = -1;
			}
			else
				emitf("\tlcall .T%d\n", x.rep[i]);
		}
		else if (!x.rep[i])
		{
			if (x.lab[i])
				emitf("%s\n", x.lab[i]);
			emitf("%s\n", x.ln[i]);
		}
	}
	if (x.lab[x.n])
		emitf("%s\n", x.lab[x.n]);
	if (x.nt)
		emitf(".sect .text\n");
	for (k = 0; k < x.nt; k++)
	{
		int a;
		if (x.t[k].in)
			continue;
		emitf(".OU%d:\n.T%d:\n", ++ovl_units, k + 1); /* a unit (ovl.h) */
		for (j = x.t[k].from; j <= x.t[k].to; j++)
		{
			for (a = 0; a < x.nt; a++)
				if (x.t[a].in == k + 1 && x.t[a].from == j)
					emitf(".T%d:\n", a + 1);
			if (j == x.t[k].to && !x.t[k].jump && !strncmp(x.ln[j], "\tlcall .", 8))
			{
				/* a runtime routine last: it returns for the thunk */
				emitf("\tljmp %s\n", x.ln[j] + 7);
				break;
			}
			emitf("%s\n", x.ln[j]);
		}
		if (j <= x.t[k].to)
			;
		else if (x.t[k].jump)
			emitf("\tljmp %s\n", x.t[k].jump);
		else
			emitf("\tret\n");
	}
	free(x.ln);
	free(x.lab);
	free(x.rep);
	free(x.runend);
	free(x.world);
	free(x.loop);
	free(x.t);
}

int main(int argc, char** argv)
{
	struct e_instr instr, *p = &instr;
	struct output_buffer file = { NULL, 0, 0 };

	while (argc > 1 && (!strcmp(argv[1], "-g") || !strcmp(argv[1], "-l")
	    || !strcmp(argv[1], "-c") || !strcmp(argv[1], "-x")))
	{
		if (argv[1][1] == 'g')
			debug_lines = 1; /* line labels (M5.2) */
		else if (argv[1][1] == 'c')
			codewin = 1; /* rom data in code memory (M3.7) */
		else if (argv[1][1] == 'x')
			no_auto_idata = 1; /* variables stay in xdata (idata_scan) */
		else
			no_window_checks = 1;
		argc--;
		argv++;
	}
	if (!EM_open(argc > 1 ? argv[1] : (char*)0))
		fatal("cannot read EM: ", EM_error);
	capture_output = &file; /* the whole file, for emit_thunked */
	/* the sections in the order of libend/em_end.s: .end (empty here)
	 * keeps .idata and .ibss at the numbers the platform links */
	emitf(".sect .text\n.sect .rom\n.sect .data\n.sect .bss\n.sect .end\n"
	       ".sect .idata\n.sect .ibss\n");
	for (;;)
	{
		EM_getinstr(p);
		if (p->em_type == EM_EOF)
			break;
		if (p->em_type == EM_FATAL)
			fatal("", EM_error);
		keep(p);
	}
	data_extents(); /* (dgc.h) */
	note_volatile();
	fold_all();
	merge_odd_copies();
	idata_scan();
	rodata_scan();
	if (codewin)
		rom_scan();
	analyse();
	emit_all();
	flush_loc();
	EM_close();
	capture_output = NULL;
	if (file.data)
	{
		/* (kept to tell led about the data the text addresses: dgc.h) */
		struct output_buffer out = { NULL, 0, 0 };
		capture_output = &out;
		file.data = asm_expand(file.data);
		if (!getenv("I51_FULL_ISR"))
			file.data = light_isrs(file.data);
		emit_thunked(file.data);
		capture_output = NULL;
		if (out.data)
		{
			fputs(out.data, stdout);
			data_groups(out.data);
		}
		free(out.data);
	}
	free(file.data);
	return 0;
}

static void dispatch(struct e_instr* p)
{
	/* an inlined case descriptor (case.h): neither label nor items */
	if (p->em_type == EM_DEFDLB)
		case_skip = case_find(p->em_dlb) != NULL;
	else if (!(p->em_type == EM_PSEU && p->em_opcode == ps_rom))
		case_skip = 0;
	if (case_skip)
		return;
	{
		switch (p->em_type)
		{
			case EM_MNEM:
				section(0);
				mnem(p);
				break;
			case EM_PSEU:
				if (p->em_opcode != ps_mes) /* messages make no code */
					flush_loc();
				pseudo(p);
				break;
			case EM_DEFILB:
				flush_loc();
				emitf(".I%d_%ld:\n", procno, (long)p->em_ilb);
				break;
			case EM_STARTMES:
				if (p->em_cst == MS_ASM)
				{
					flush_loc();
					asm_block(p, body + nbody);
				}
				break;
			case EM_DEFDLB:
				/* Several labels may name the same data. */
				if (!pending[0])
				{
					pending_dlb = p->em_dlb;
					pending_lab = (size_t)(p - body);
					pending_idata = p->em_dlb < niddlb && iddlb[p->em_dlb];
					pending_rodata = rodata_def(p);
				}
				snprintf(pending + strlen(pending), sizeof(pending) - strlen(pending),
				    ".D%ld:\n", (long)p->em_dlb);
				break;
			case EM_DEFDNAM:
				if (!pending[0])
				{
					pending_lab = (size_t)(p - body);
					pending_idata = idata_suffix(p->em_dnam) || idata_name(p->em_dnam);
					pending_rodata = rodata_def(p);
				}
				pending_named = 1;
				snprintf(pending + strlen(pending), sizeof(pending) - strlen(pending),
				    "_%s:\n", p->em_dnam);
				break;
			default: /* messages */
				break;
		}
	}
}
