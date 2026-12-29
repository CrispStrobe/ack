/*
 * Thumb (ARMv6-M) assembler: encoders and literal pool.
 *
 * Every 16-bit form of ARMv6-M is encoded here, plus the 32-bit forms
 * BL, MRS, MSR, DMB, DSB and ISB.  Branches to a label in the same section
 * are resolved by the assembler (pass 3); a BL to another section or to an
 * external symbol is left to the linker as a RELOTHUMBBL|RELPC relocation
 * whose stored value is the offset from the instruction's own address.
 *
 * Literal pool: `ldr rd, =expr` records the expression; `.ltorg` emits the
 * literals as .data4 words (with RELO4 relocations) and pass 2 remembers
 * where each word landed so that pass 3 can encode `ldr rd, [pc, #off]`.
 * There is no automatic placement: a source file must place its pool with
 * an explicit `.ltorg`.
 */
#define RCSID5 "$Id$"

/* Literals are numbered per file (see th_map): the code generator gives every
 * `.ltorg` its own pool, so this is a total, not a per-pool limit.  A big
 * source such as the C library's scanf needs more than a thousand. */

#define LITSZ	8192

/* Set by `.thumb_func`, consumed by the next label (see mach0.c). */
static int th_funcnext;
static struct {
	void*	ip;
} th_funclabels[LITSZ];
static int th_nfunclabels;

void th_thumb_func(void)
{
	th_funcnext = 1;
}

/*
 * Called from newlabel() for every label definition: remembers the symbol of
 * a `.thumb_func` directive, so that its exported value can carry the Thumb
 * state bit (newident()).  A label's value itself stays even, like GNU as.
 */
void th_note_label(void* ip)
{
	int i;
	int wanted = th_funcnext;

	th_funcnext = 0;
	for (i = 0; i < th_nfunclabels; i++)
		if (th_funclabels[i].ip == ip)
			return;
	if (!wanted)
		return;
	if (th_nfunclabels >= LITSZ) {
		fatal("thumb: too many .thumb_func labels");
		return;
	}
	th_funclabels[th_nfunclabels++].ip = ip;
}

/*
 * Called for every `.data4`-style word the grammar emits: if the expression is
 * the address of a `.thumb_func` symbol of this assembly, set the Thumb state
 * bit.  The expression itself no longer knows which symbol it came from, so
 * the grammar's `last_it` is used, checked against the value to avoid adding
 * the bit to an unrelated constant.
 */
void th_data_value(void* p)
{
	expr_t* e = p;
	int t = e->typ & S_TYP;

	if (t == S_ABS || t == S_UND || t == S_COM || last_it == NULL)
		return;
	if (th_is_func(last_it) && (valu_t)load(last_it) == e->val)
		e->val |= 1;
}

int th_is_func(void* ip)
{
	int i;

	for (i = 0; i < th_nfunclabels; i++)
		if (th_funclabels[i].ip == ip)
			return 1;
	return 0;
}

/* rl_mask, rl_bad and th_zero live in comm3.c / mach1.c; see there. */

struct th_lit {
	expr_t	e;
	int	nami;			/* relonami for an undefined symbol */
	int	seq;			/* index in the per-pass order */
	ADDR_T	site;			/* address of the ldr instruction */
};

static struct th_lit th_pending[LITSZ];
static int th_npending;
static struct {
	ADDR_T	site;
	ADDR_T	pool;
} th_map[LITSZ];
static int th_nmap;
static int th_seq;
static short th_pass = -1;

static void th_pool_sync(void)
{
	if (pass != th_pass) {
		th_pass = pass;
		th_npending = 0;
		th_seq = 0;
		if (pass == PASS_2)
			th_nmap = 0;
	}
}

void th_emit16(int hw)
{
	emit2(hw & 0xffff);
}

void th_emit32(int hw1, int hw2)
{
	emit2(hw1 & 0xffff);
	emit2(hw2 & 0xffff);
}

void th_high(int op, int rd, int rm);
void th_alu(int op, int rm, int rd);

static void th_low(int r, const char *what)
{
	if (r < 0 || r > 7)
		serror("thumb: %s needs a low register (r0-r7)", what);
}

static int th_operand(expr_t e, const char *what)
{
	return (int)e.val;
}

/* ---------- shift and data processing ---------- */

void th_shift_imm(int op, expr_t imm, int rm, int rd)
{
	int n = th_operand(imm, "shift");

	th_low(rm, "shift");
	th_low(rd, "shift");
	if (op == 0) {
		if (n < 0 || n > 31)
			serror("thumb: lsl needs #0..#31");
	} else if (n < 1 || n > 32)
		serror("thumb: lsr/asr needs #1..#32");
	th_emit16((op << 11) | ((n & 31) << 6) | (rm << 3) | rd);
}

void th_shift_reg(int op, int rm, int rd)
{
	th_low(rm, "shift");
	th_low(rd, "shift");
	th_emit16(0x4000 | ((op + 2) << 6) | (rm << 3) | rd);
}

void th_add_imm8(int rd, expr_t imm)
{
	int n = th_operand(imm, "add");

	if (rd == 13) {
		if (n < 0 || n > 508 || (n & 3))
			serror("thumb: add sp needs a multiple of 4 in 0..508");
		th_emit16(0xb000 | (n >> 2));
		return;
	}
	th_low(rd, "add");
	if (n < 0 || n > 255)
		serror("thumb: adds needs #0..#255");
	th_emit16(0x3000 | (rd << 8) | n);
}

void th_add3_imm(int rd, int rn, expr_t imm)
{
	int n = th_operand(imm, "add");

	if (rn == 13) {
		th_low(rd, "add rd, sp, #imm");
		if (n < 0 || n > 1020 || (n & 3))
			serror("thumb: add rd, sp, #imm needs a multiple of 4 in 0..1020");
		th_emit16(0xa800 | (rd << 8) | (n >> 2));
		return;
	}
	serror("thumb: use 'adds' for the three-register immediate form");
}

void th_add3(int rd, int rn, int rm)
{
	if (rn != 13 || rd != 13) {
		serror("thumb: use 'adds' for the three-register form");
		return;
	}
	th_emit16(0x4485 | ((rm & 7) << 3) | ((rm >> 3) << 6));
}

void th_adds_imm8(int rd, expr_t imm)
{
	int n = th_operand(imm, "adds");

	th_low(rd, "adds");
	if (n < 0 || n > 255)
		serror("thumb: adds needs #0..#255");
	th_emit16(0x3000 | (rd << 8) | n);
}

void th_adds_imm3(int rd, int rn, expr_t imm)
{
	int n = th_operand(imm, "adds");

	th_low(rd, "adds");
	th_low(rn, "adds");
	if (n < 0 || n > 7)
		serror("thumb: adds rd, rn, #imm needs #0..#7");
	th_emit16(0x1c00 | (n << 6) | (rn << 3) | rd);
}

void th_adds_reg(int rd, int rn, int rm)
{
	th_low(rd, "adds");
	th_low(rn, "adds");
	th_low(rm, "adds");
	th_emit16(0x1800 | (rm << 6) | (rn << 3) | rd);
}

void th_sub_imm8(int rd, expr_t imm)
{
	int n = th_operand(imm, "sub");

	if (rd == 13) {
		if (n < 0 || n > 508 || (n & 3))
			serror("thumb: sub sp needs a multiple of 4 in 0..508");
		th_emit16(0xb080 | (n >> 2));
		return;
	}
	th_low(rd, "sub");
	if (n < 0 || n > 255)
		serror("thumb: subs needs #0..#255");
	th_emit16(0x3800 | (rd << 8) | n);
}

void th_sub_imm3(int rd, int rn, expr_t imm)
{
	int n = th_operand(imm, "sub");

	th_low(rd, "sub");
	th_low(rn, "sub");
	if (n < 0 || n > 7)
		serror("thumb: subs rd, rn, #imm needs #0..#7");
	th_emit16(0x1e00 | (n << 6) | (rn << 3) | rd);
}

void th_sub_reg(int rd, int rn, int rm)
{
	th_low(rd, "sub");
	th_low(rn, "sub");
	th_low(rm, "sub");
	th_emit16(0x1a00 | (rm << 6) | (rn << 3) | rd);
}

void th_high(int op, int rd, int rm)
{
	th_emit16(0x4400 | (op << 8) | ((rm >> 3) << 6) | ((rm & 7) << 3)
		| ((rd >> 3) << 7) | (rd & 7));
}

void th_movs_imm(int rd, expr_t imm)
{
	int n = th_operand(imm, "movs");

	th_low(rd, "movs");
	if (n < 0 || n > 255)
		serror("thumb: movs needs #0..#255");
	th_emit16(0x2000 | (rd << 8) | n);
}

/* movs rd, rm is LSL rd, rm, #0 on ARMv6-M */
void th_movs_reg(int rd, int rm)
{
	th_low(rd, "movs");
	th_low(rm, "movs");
	th_emit16((rm << 3) | rd);
}

void th_cmp_imm(int rn, expr_t imm)
{
	int n = th_operand(imm, "cmp");

	th_low(rn, "cmp");
	if (n < 0 || n > 255)
		serror("thumb: cmp needs #0..#255");
	th_emit16(0x2800 | (rn << 8) | n);
}

/* cmp rn, rm: GNU as uses the ALU form (also flag-setting) when both
 * registers are low, and the high-register form when one is r8-r15. */
void th_cmp_reg(int rn, int rm)
{
	if (rn <= 7 && rm <= 7)
		th_alu(10, rm, rn);
	else
		th_high(1, rn, rm);
}

void th_alu(int op, int rm, int rd)
{
	th_low(rm, "data processing");
	th_low(rd, "data processing");
	th_emit16(0x4000 | (op << 6) | (rm << 3) | rd);
}

void th_neg(int rn, int rd)
{
	th_low(rn, "neg");
	th_low(rd, "neg");
	th_emit16(0x4240 | (rn << 3) | rd);
}

void th_rsbs(int rd, int rn, expr_t imm)
{
	if (th_operand(imm, "rsbs") != 0)
		serror("thumb: only 'rsbs rd, rn, #0' exists on ARMv6-M");
	th_neg(rn, rd);
}

void th_extend(int op, int rm, int rd)
{
	th_low(rm, "extend");
	th_low(rd, "extend");
	th_emit16(0xb200 | (op << 6) | (rm << 3) | rd);
}

void th_rev(int op, int rm, int rd)
{
	th_low(rm, "rev");
	th_low(rd, "rev");
	th_emit16(0xba00 | (op << 6) | (rm << 3) | rd);
}

/* ---------- loads and stores ---------- */

static const struct {
	int	immbase;
	int	regop;
	int	scale;
	int	immok;
} th_ldst_tab[8] = {
	{ 0x6800, 0x5800, 4, 1 },	/* ldr */
	{ 0x6000, 0x5000, 4, 1 },	/* str */
	{ 0x7800, 0x5c00, 1, 1 },	/* ldrb */
	{ 0x7000, 0x5400, 1, 1 },	/* strb */
	{ 0x8800, 0x5a00, 2, 1 },	/* ldrh */
	{ 0x8000, 0x5200, 2, 1 },	/* strh */
	{ 0,      0x5600, 1, 0 },	/* ldrsb */
	{ 0,      0x5e00, 2, 0 }	/* ldrsh */
};

void th_ldst(int mnem, int rd, int rn, int rm, int regform, expr_t imm)
{
	int n = th_operand(imm, "load/store");

	th_low(rd, "load/store");
	if (regform) {
		th_low(rn, "load/store");
		th_low(rm, "load/store");
		th_emit16(th_ldst_tab[mnem].regop | (rm << 6) | (rn << 3) | rd);
		return;
	}
	if (!th_ldst_tab[mnem].immok) {
		serror("thumb: ldrsb/ldrsh only have the register-offset form");
		return;
	}
	if (rn == 15) {
		if (mnem != 0) {
			serror("thumb: only ldr has the [pc, #imm] form");
			return;
		}
		if (n < 0 || n > 1020 || (n & 3))
			serror("thumb: ldr [pc, #imm] needs a multiple of 4 in 0..1020");
		th_emit16(0x4800 | (rd << 8) | (n >> 2));
		return;
	}
	if (rn == 13) {
		if (mnem > 1) {
			serror("thumb: only ldr/str have the [sp, #imm] form");
			return;
		}
		if (n < 0 || n > 1020 || (n & 3))
			serror("thumb: ldr/str [sp, #imm] needs a multiple of 4 in 0..1020");
		th_emit16((mnem == 0 ? 0x9800 : 0x9000) | (rd << 8) | (n >> 2));
		return;
	}
	th_low(rn, "load/store");
	if (n < 0 || n % th_ldst_tab[mnem].scale || n / th_ldst_tab[mnem].scale > 31)
		serror("thumb: offset out of range for this load/store");
	th_emit16(th_ldst_tab[mnem].immbase
		| ((n / th_ldst_tab[mnem].scale) << 6) | (rn << 3) | rd);
}

void th_ldr_lit(int mnem, int rd, expr_t e)
{
	int imm8 = 0;

	if (mnem != 0) {
		serror("thumb: only ldr has a literal-pool form");
		return;
	}
	th_low(rd, "ldr");
	th_pool_sync();
	if (th_npending >= LITSZ) {
		serror("thumb: literal pool overflow");
		return;
	}
	/* A literal that holds the address of a Thumb function of this
	 * assembly carries the Thumb state bit (see th_data_value). */
	th_data_value(&e);
	th_pending[th_npending].e = e;
	th_pending[th_npending].nami = 0;
	if ((e.typ & S_TYP) == S_UND) {
		th_pending[th_npending].nami = (int)relonami;
		relonami = 0;
	}
	th_pending[th_npending].site = DOTVAL;
	th_pending[th_npending].seq = th_seq;
	if (pass == PASS_3) {
		int off;

		if (th_seq >= th_nmap)
			serror("thumb: literal pool layout changed between passes");
		else {
			off = (int)th_map[th_seq].pool
				- (((int)th_map[th_seq].site + 4) & ~3);
			if (off < 0 || off > 1020 || (off & 3))
				serror("thumb: literal %d out of reach of its ldr (%d bytes)",
					th_seq, off);
			else
				imm8 = off >> 2;
		}
	}
	th_npending++;
	th_seq++;
	th_emit16(0x4800 | (rd << 8) | imm8);
}

void th_ltorg(void)
{
	int i;

	th_pool_sync();
	align(4);
	for (i = 0; i < th_npending; i++) {
		if (pass == PASS_2) {
			int seq = th_pending[i].seq;

			if (seq >= LITSZ)
				fatal("thumb: literal pool overflow");
			th_map[seq].site = th_pending[i].site;
			th_map[seq].pool = DOTVAL;
			th_nmap = seq + 1;
		}
		if (th_pending[i].nami)
			relonami = th_pending[i].nami;
#ifdef RELOCATION
		if (rflag != 0 && PASS_RELO)
			newrelo(th_pending[i].e.typ, RELO4);
#endif
		emit4(th_pending[i].e.val);
	}
	th_npending = 0;
}

/* A word of this section up to 1020 bytes after the instruction. */
static int th_pc_word(expr_t e, const char *what)
{
	int t = e.typ & S_TYP;
	int off = (int)e.val - (((int)DOTVAL + 4) & ~3);

	if (pass != PASS_3)
		return 0;
	if (t != S_ABS && t != DOTTYP) {
		serror("thumb: %s: the label must be in this section", what);
		return 0;
	}
	if (off < 0 || off > 1020 || (off & 3)) {
		serror("thumb: %s target out of range (0..1020, word aligned)", what);
		return 0;
	}
	return off >> 2;
}

void th_adr(expr_t e, int rd)
{
	th_low(rd, "adr");
	th_emit16(0xa000 | (rd << 8) | th_pc_word(e, "adr"));
}

void th_ldr_label(int mnem, int rd, expr_t e)
{
	if (mnem != 0) {
		serror("thumb: only ldr has the form with a label");
		return;
	}
	th_low(rd, "ldr");
	th_emit16(0x4800 | (rd << 8) | th_pc_word(e, "ldr"));
}

/* ---------- stack, hints and system ---------- */

/* ldmia/stmia rn, {r0-r7}: rn is higher by four bytes for each register after
 * it, unless ldmia loads rn itself. */
void th_multiple(int load, int rn, int mask, int bad)
{
	if (rn < 0 || rn > 7 || bad || (mask & ~0xff) || mask == 0) {
		serror("thumb: ldmia and stmia take r0-r7, {r0-r7}");
		return;
	}
	if (!load && (mask & (1 << rn)) && (mask & ((1 << rn) - 1)))
		serror("thumb: stmia with its base register, which is not the first");
	th_emit16((load ? 0xc800 : 0xc000) | (rn << 8) | mask);
}

void th_push(int mask, int bad)
{
	if (bad || (mask & ~(((1 << 8) - 1) | (1 << 14))))
		serror("thumb: push takes {r0-r7, lr}");
	th_emit16(0xb400 | (mask & 0xff) | ((mask & (1 << 14)) ? 0x100 : 0));
}

void th_pop(int mask, int bad)
{
	if (bad || (mask & ~(((1 << 8) - 1) | (1 << 15))))
		serror("thumb: pop takes {r0-r7, pc}");
	th_emit16(0xbc00 | (mask & 0xff) | ((mask & (1 << 15)) ? 0x100 : 0));
}

void th_hint(int n)
{
	if (n == 0)
		/* ARMv6-M has no NOP hint; the condition-free nop is mov r8, r8 */
		th_emit16(0x46c0);
	else
		th_emit16(0xbf00 | (n << 4));
}

void th_imm16(int base, expr_t e)
{
	int n = th_operand(e, "immediate");

	if (n < 0 || n > 255)
		serror("thumb: immediate out of range (#0..#255)");
	th_emit16(base | (n & 0xff));
}

void th_mrs(int rd, int sysm)
{
	if (rd > 12)
		serror("thumb: mrs needs r0-r12");
	th_emit32(0xf3ef, 0x8000 | (rd << 8) | sysm);
}

void th_msr(int sysm, int rn)
{
	if (rn > 12)
		serror("thumb: msr needs r0-r12");
	th_emit32(0xf380 | (rn & 0xf), 0x8800 | sysm);
}

void th_barrier(int val)
{
	th_emit32(0xf3bf, val);
}

void th_cps(int im, int flag)
{
	/* cpsie i 0xb662, cpsid i 0xb672, cpsie f 0xb661, cpsid f 0xb671 */
	th_emit16(0xb660 | (im ? 0x10 : 0) | (flag ? 0x01 : 0x02));
}

/* ---------- control flow ---------- */

void th_b(expr_t e)
{
	int d = 0;

	if (pass == PASS_3) {
		int t = e.typ & S_TYP;

		if (t != S_ABS && t != DOTTYP) {
			serror("thumb: b: the target must be in this section");
		} else {
			d = (int)(e.val & ~1) - ((int)DOTVAL + 4);
			if (d < -2048 || d > 2046 || (d & 1))
				serror("thumb: b: target out of range (+/-2046 bytes)");
		}
	}
	th_emit16(0xe000 | ((d >> 1) & 0x7ff));
}

void th_bcond(int cond, expr_t e)
{
	int d = 0;

	if (pass == PASS_3) {
		int t = e.typ & S_TYP;

		if (t != S_ABS && t != DOTTYP) {
			serror("thumb: conditional branch: the target must be in this section");
		} else {
			d = (int)(e.val & ~1) - ((int)DOTVAL + 4);
			if (d < -256 || d > 254 || (d & 1))
				serror("thumb: conditional branch out of range (+/-254 bytes)");
		}
	}
	th_emit16(0xd000 | (cond << 8) | ((d >> 1) & 0xff));
}

/* Pack a signed byte offset into the two halfwords of a Thumb BL. */
static void th_bl_emit(unsigned d)
{
	int s, i1, i2, j1, j2;

	s = (d >> 24) & 1;
	i1 = (d >> 23) & 1;
	i2 = (d >> 22) & 1;
	j1 = !(i1 ^ s);
	j2 = !(i2 ^ s);
	th_emit32(0xf000 | (s << 10) | ((d >> 12) & 0x3ff),
		0xd000 | (j1 << 13) | (j2 << 11) | ((d >> 1) & 0x7ff));
}

void th_bl(expr_t e)
{
	int t = e.typ & S_TYP;

	/* The expression already includes any explicit addend, even for an
	 * undefined symbol. Preserve it in the RELPC slot until final link.
	 * Discard the Thumb state bit when computing the instruction address. */
	uvalu_t d = ((uvalu_t)e.val & ~(uvalu_t)1) - (uvalu_t)DOTVAL - 4;

#ifdef RELOCATION
	if (t != S_ABS && t != DOTTYP && rflag != 0 && PASS_RELO)
		newrelo(e.typ, RELOTHUMBBL | RELPC);
#endif
	if (pass == PASS_3 && ((d & 1) || d + 16777216 >= 33554432))
		serror("thumb: bl: target out of range (+/-16 MB)");
	th_bl_emit((unsigned)d);
}

void th_bx(int rm, int link)
{
	th_emit16(0x4700 | (link ? 0x80 : 0) | ((rm & 7) << 3) | ((rm >> 3) << 6));
}
