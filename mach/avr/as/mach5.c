/*
 * AVR (ATmega328P, avr5) assembler: encoders.
 *
 * Every halfword is emitted little-endian by emit2(), which is what the AVR
 * wants; the 24-bit forms (jmp, call) are an opcode halfword followed by the
 * 22-bit word address, again low halfword first.
 *
 * Branches.  `rjmp`/`rcall` hold a 12-bit signed *word* offset from the
 * instruction after the branch, the conditional branches a 7-bit one.  A
 * target in the same section (or an absolute address) is resolved here in
 * PASS_3, without a relocation record, and refused when the field cannot hold
 * it: there is no relaxation, because an AVR branch would have to grow into
 * `jmp' or into an inverted branch around one, and that would change the size
 * the earlier passes counted.  The code generator therefore emits `jmp' and
 * `call' wherever the distance is not bounded by a single function.
 *
 * A name it cannot resolve yet (undefined, common, or in another section
 * while this assembler is looking at one module) goes to the linker as a
 * RELOAVR13/RELOAVR7 relocation.  led subtracts the address of the branch
 * itself and adds the name's value, so the stored offset is the target's
 * offset within its own section - 0 while it is unknown.
 *
 * Absolute relocations (jmp, call, lds, sts, lo8/hi8, pm_*) store the
 * symbol's value as it stands in its own section. For a high-byte field, a
 * local relocation symbol keeps the full addend until led knows the section
 * base and can account for a carry out of the low byte.
 */
#define RCSID5 "$Id$"

int
mref_ptr(int v)
{
	return v >> 2;
}

int
mref_mode(int v)
{
	return v & 3;
}

void
avr_emit2(int hw)
{
	emit2(hw & 0xffff);
}

void
avr_emit4(int hw1, int hw2)
{
	emit2(hw1 & 0xffff);
	emit2(hw2 & 0xffff);
}

static void
avr_badreg(int rd, const char *what)
{
	if (rd < 0 || rd > 31)
		serror("avr: %s: register number %d is not 0..31", what, rd);
}

/* The immediate forms (ldi, andi, ori, subi, sbci, cpi) address r16-r31
 * only; the assembler encodes (rd - 16) in four bits. */
static void
avr_lowhigh(int rd, const char *what)
{
	if (rd < 16 || rd > 31)
		serror("avr: %s needs r16..r31", what);
}

/* Check an absolute immediate in the last pass.  Returns the value. */
static int
avr_absimm(expr_t e, long lo, long hi, const char *what)
{
	if (pass != PASS_3)
		return 0;
	if ((e.typ & S_TYP) != S_ABS) {
		serror("avr: %s needs an absolute immediate "
		       "(use lo8()/hi8() for an address)", what);
		return 0;
	}
	if (e.val < lo || e.val > hi) {
		serror("avr: %s: %ld is outside %ld..%ld", what,
		       (long)e.val, lo, hi);
		return 0;
	}
	return (int)e.val;
}

/* ---------- the ALU forms ---------- */

/* OP rd,rr: the second register's high bit lives in bit 9 of the opcode. */
void
avr_movrr(int opc, int rd, int rr)
{
	avr_badreg(rd, "two-register instruction");
	avr_badreg(rr, "two-register instruction");
	avr_emit2(opc | ((rd & 0x1f) << 4) | (rr & 0x0f)
		  | ((rr & 0x10) << 5));
}

void
avr_one(int opc, int rd)
{
	avr_badreg(rd, "one-register instruction");
	avr_emit2(opc | ((rd & 0x1f) << 4));
}

void
avr_none(int hw)
{
	avr_emit2(hw);
}

void
avr_ser(int rd)
{
	avr_lowhigh(rd, "ser");
	avr_emit2(0xef0f | ((rd - 16) << 4));
}

void
avr_imm8(int opc, int rd, expr_t e)
{
	int k;

	avr_lowhigh(rd, "the immediate forms");
	k = avr_absimm(e, 0, 0xff, "the immediate forms") & 0xff;
	avr_emit2(opc | ((rd - 16) << 4) | ((k & 0xf0) << 4) | (k & 0x0f));
}

/* cbr is andi with the complement of its operand. */
void
avr_cbr(int rd, expr_t e)
{
	expr_t t = e;

	avr_lowhigh(rd, "cbr");
	t.val = ~t.val & 0xff;
	avr_imm8(0x7000, rd, t);
}

#ifdef RELOCATION
static void
avr_high_relo(expr_t *e, int type, unsigned int lost_bits)
{
#ifndef ASLD
	int section = e->typ & S_TYP;
	if (section >= S_MIN && !(e->typ & S_COM)) {
		/* The instruction cannot hold the full section-relative addend.
		 * Let the linker relocate the complete address via a local name. */
		if (PASS_SYMB)
			newsymb(NULL, section, 0, e->val);
		if (pass == PASS_3)
			relonami = nname;
		newrelo(S_UND, type);
		e->val = 0;
		return;
	}
	if (pass == PASS_3 && (section == S_UND || (e->typ & S_COM)) &&
	    ((unsigned long)e->val & ((1U << lost_bits) - 1)) != 0)
		serror("AVR high-byte relocation cannot represent this external addend");
#else
	(void)lost_bits;
#endif
	newrelo(e->typ, type);
}
#endif

void
avr_lo8(int opc, int fn, int rd, expr_t e)
{
	int k = 0;
	int ty = RELOAVRLO8;

	avr_lowhigh(rd, "the immediate forms");
	switch (fn) {
	case 0:  ty = RELOAVRLO8;   break;
	case 1:  ty = RELOAVRHI8;   break;
	case 2:  ty = RELOAVRLO8PM; break;
	case 3:  ty = RELOAVRHI8PM; break;
	default:
		serror("avr: pm() can only be used in a data word");
		return;
	}
#ifdef RELOCATION
	if (rflag != 0 && PASS_RELO) {
		if (fn == 1 || fn == 3)
			avr_high_relo(&e, ty, fn == 1 ? 8 : 9);
		else
			newrelo(e.typ, ty);
	}
#endif
	if (pass == PASS_3) {
		switch (fn) {
		case 0:  k = (int)e.val & 0xff;          break;
		case 1:  k = ((int)e.val >> 8) & 0xff;   break;
		case 2:  k = ((int)e.val >> 1) & 0xff;   break;
		case 3:  k = ((int)e.val >> 9) & 0xff;   break;
		}
	}
	avr_emit2(opc | ((rd - 16) << 4) | ((k & 0xf0) << 4) | (k & 0x0f));
}

void
avr_adiw(int opc, int rd, expr_t e)
{
	int k;

	if (rd != 24 && rd != 26 && rd != 28 && rd != 30)
		serror("avr: adiw/sbiw needs r24, r26, r28 or r30");
	k = avr_absimm(e, 0, 63, "adiw/sbiw");
	avr_emit2(opc | ((k & 0x30) << 2) | (((rd - 24) >> 1) << 4)
		  | (k & 0x0f));
}

void
avr_movw(int rd, int rr)
{
	if ((rd & 1) || (rr & 1))
		serror("avr: movw needs an even register pair");
	avr_badreg(rd, "movw");
	avr_badreg(rr, "movw");
	avr_emit2(0x0100 | ((rd >> 1) << 4) | (rr >> 1));
}

/* ---------- i/o space and bits ---------- */

void
avr_in(int rd, expr_t e)
{
	int a;

	avr_badreg(rd, "in");
	a = avr_absimm(e, 0, 63, "in");
	avr_emit2(0xb000 | ((a & 0x30) << 5) | ((rd & 0x1f) << 4)
		  | (a & 0x0f));
}

void
avr_out(expr_t e, int rd)
{
	int a;

	avr_badreg(rd, "out");
	a = avr_absimm(e, 0, 63, "out");
	avr_emit2(0xb800 | ((a & 0x30) << 5) | ((rd & 0x1f) << 4)
		  | (a & 0x0f));
}

void
avr_sbi(int opc, expr_t a, expr_t bit)
{
	int addr = avr_absimm(a, 0, 31, "sbi/sbiw");
	int b = avr_absimm(bit, 0, 7, "sbi/cbi/sbic/sbis");

	avr_emit2(opc | ((addr & 0x1f) << 3) | b);
}

void
avr_bitreg(int opc, int rd, expr_t bit)
{
	int b = avr_absimm(bit, 0, 7, "sbrc/sbrs/bst/bld");

	avr_badreg(rd, "sbrc/sbrs/bst/bld");
	avr_emit2(opc | ((rd & 0x1f) << 4) | b);
}

void
avr_bset(int opc, expr_t e)
{
	int n = avr_absimm(e, 0, 7, "bset/bclr");

	avr_emit2(opc | ((n & 7) << 4));
}

/* ---------- control flow ---------- */

/* The word offset that goes into a branch field, from the expression `e'
 * (target) and the current location.  Returns 0 in the earlier passes and
 * leaves the value to the linker for an external name. */
static int
avr_reladdr(expr_t e, int bits, int ty, const char *what)
{
	int t = e.typ & S_TYP;
	long dist;
	long k;

	if (t == S_ABS || t == DOTTYP) {
		/* The assembler resolves it: the field holds the distance from
		 * the end of the branch.  No relocation record: led would have
		 * to know that the offset is counted from the branch, and its
		 * generic pc-relative handling cannot express that. */
		if (pass != PASS_3)
			return 0;
		dist = (long)e.val - ((long)DOTVAL + 2);
		k = dist >> 1;
		if ((dist & 1) || k < -(1L << (bits - 1))
		    || k > (1L << (bits - 1)) - 1)
			serror("avr: %s: target %ld bytes away does not fit "
			       "in %d bits", what, (long)dist, bits);
		return (int)k;
	}
	/* An undefined, common or other-section name: led subtracts the
	 * address of the branch itself (see the RELOAVR13/RELOAVR7 case in
	 * relocate()) so the stored value is the target's offset in its own
	 * section, which is 0 while unknown. */
#ifdef RELOCATION
	if (rflag != 0 && PASS_RELO)
		newrelo(e.typ, ty);
#endif
	if (pass != PASS_3)
		return 0;
	return (int)((long)e.val >> 1);
}

void
avr_rjmp(int opc, expr_t e)
{
	int k;

	if ((opc & 0xffff) == 0xc000)
		k = avr_reladdr(e, 12, RELOAVR13, "rjmp");
	else
		k = avr_reladdr(e, 12, RELOAVR13, "rcall");
	avr_emit2(opc | (k & 0xfff));
}

/* The conditional branches: 1111 00kk kkkk ssss (set) or ...01.... (clear);
 * the opcode already carries the status-bit field. */
void
avr_branch(int opc, expr_t e)
{
	int k = avr_reladdr(e, 7, RELOAVR7, "branch");

	avr_emit2(opc | ((k & 0x7f) << 3));
}

/* The general form, brbs/brbc with an explicit status bit: the bit field is
 * the low three bits of the instruction and the offset starts above it. */
void
avr_branchs(int opc, int bit, expr_t e)
{
	int k = avr_reladdr(e, 7, RELOAVR7, "branch");

	avr_emit2(opc | (bit & 7) | ((k & 0x7f) << 3));
}

void
avr_call(int opc, expr_t e)
{
	long k = 0;

	if (pass == PASS_3) {
		int t = e.typ & S_TYP;

		if (t == S_ABS || t == DOTTYP) {
			if (e.val < 0 || e.val > 0x7ffffeL || (e.val & 1))
				serror("avr: %s: address %ld is outside the "
				       "22-bit word range",
				       (opc & 0xffff) == 0x940c ? "jmp" : "call",
				       (long)e.val);
		}
		k = (long)e.val >> 1;
	}
#ifdef RELOCATION
	if (rflag != 0 && PASS_RELO)
		newrelo(e.typ, RELOAVRCALL);
#endif
	avr_emit4(opc | (((k >> 17) & 0x0f) << 4) | (((k >> 21) & 1) << 8)
		  | ((k >> 16) & 1), (int)(k & 0xffff));
}

/* ---------- memory operands ---------- */

/* ld/st with a pointer register: the mode picks one of three opcodes. */
void
avr_ldst(int store, int ptr, int mode, int rd)
{
	static const int opc[2][3][3] = {
		{	/* ld */
			{ 0x900c, 0x900d, 0x900e },	/* X, X+, -X */
			{ 0x8008, 0x9009, 0x900a },	/* Y, Y+, -Y */
			{ 0x8000, 0x9001, 0x9002 }	/* Z, Z+, -Z */
		},
		{	/* st */
			{ 0x920c, 0x920d, 0x920e },
			{ 0x8208, 0x9209, 0x920a },
			{ 0x8200, 0x9201, 0x9202 }
		}
	};

	if (ptr < 0 || ptr > 2 || mode < 0 || mode > 2) {
		serror("avr: bad memory operand");
		return;
	}
	avr_badreg(rd, "ld/st");
	avr_emit2(opc[store != 0][ptr][mode] | ((rd & 0x1f) << 4));
}

/* ldd/std: Y+q or Z+q, q in 0..63, split over three fields. */
void
avr_ldd(int store, int ptr, int rd, expr_t q)
{
	int n, base;

	if (ptr != 1 && ptr != 2)
		serror("avr: ldd/std needs Y or Z");
	else if (ptr == 1)
		base = store ? 0x8208 : 0x8008;
	else
		base = store ? 0x8200 : 0x8000;
	avr_badreg(rd, "ldd/std");
	n = avr_absimm(q, 0, 63, "ldd/std displacement");
	avr_emit2(base | ((n & 0x20) << 8) | ((n & 0x18) << 7)
		  | ((rd & 0x1f) << 4) | (n & 0x07));
}

/* lds/sts: a 16-bit data-space address after the opcode. */
void
avr_lds(int store, int rd, expr_t e)
{
	avr_badreg(rd, "lds/sts");
	emit2((store ? 0x9200 : 0x9000) | ((rd & 0x1f) << 4));
#ifdef RELOCATION
	if (rflag != 0 && PASS_RELO)
		newrelo(e.typ, RELO2);
#endif
	emit2((int)(e.val & 0xffff));
}

void
avr_lpm(int rd, int ptr, int mode)
{
	if (ptr != 2 || (mode != 0 && mode != 1))
		serror("avr: lpm needs Z or Z+");
	avr_badreg(rd, "lpm");
	avr_emit2((mode ? 0x9005 : 0x9004) | ((rd & 0x1f) << 4));
}

/* A data word holding a code word address or one of its bytes:
 *      .data2 pm(label)        .data1 lo8(label)        .data1 hi8(label) */
void
avr_data(int size, int fn, expr_t e)
{
	int ty;
	valu_t v;

	if (size == RELO2 && fn == 4) {
		ty = RELOAVRPM;
		v = (valu_t)e.val >> 1;		/* the field holds a word address */
	} else if (size == RELO1 && fn == 0) {
		ty = RELO1;
		v = (valu_t)e.val & 0xff;
	} else if (size == RELO1 && fn == 1) {
		ty = RELOAVR8HI;
		v = 0;
	} else {
		serror("avr: only .data1 lo8()/hi8() and .data2 pm() are defined");
		return;
	}
#ifdef RELOCATION
	if (rflag != 0 && PASS_RELO) {
		if (ty == RELOAVR8HI)
			avr_high_relo(&e, ty, 8);
		else
			newrelo(e.typ, ty);
	}
#endif
	if (ty == RELOAVR8HI)
		v = ((valu_t)e.val >> 8) & 0xff;
	emitx(v, size);
}
