/*
 * Thumb (ARMv6-M) assembler: declarations.
 *
 * The encoders live in mach5.c (compiled as part of comm8.c); the grammar in
 * mach4.c calls them.  Register numbers are always 0..15 (r0..r12, sp=13,
 * lr=14, pc=15).
 */
#define RCSID1 "$Id$"

/* instruction emitters */
void th_emit16(int hw);
void th_emit32(int hw1, int hw2);

/* State shared with the grammar.  comm3.c #defines `extern` to nothing so
   that the declarations below allocate storage there and only there; mach5.c
   must not define them as well (gcc 10+ defaults to -fno-common, so two
   definitions collide).  th_zero needs an initialiser that storage in .bss
   cannot carry, so it is a compound literal instead of a variable. */
extern int rl_mask;		/* register list being built */
extern int rl_bad;		/* register list contains something invalid */
#define th_zero ((expr_t){ S_ABS, 0 })	/* an absolute zero operand */

/* shift and data processing */
void th_shift_imm(int op, expr_t imm, int rm, int rd);
void th_shift_reg(int op, int rm, int rd);
void th_add_imm8(int rd, expr_t imm);
void th_add3_imm(int rd, int rn, expr_t imm);
void th_add3(int rd, int rn, int rm);
void th_adds_imm8(int rd, expr_t imm);
void th_adds_imm3(int rd, int rn, expr_t imm);
void th_adds_reg(int rd, int rn, int rm);
void th_sub_imm8(int rd, expr_t imm);
void th_sub_imm3(int rd, int rn, expr_t imm);
void th_sub_reg(int rd, int rn, int rm);
void th_high(int op, int rd, int rm);
void th_movs_imm(int rd, expr_t imm);
void th_movs_reg(int rd, int rm);
void th_cmp_imm(int rn, expr_t imm);
void th_alu(int op, int rm, int rd);
void th_cmp_reg(int rn, int rm);
void th_neg(int rn, int rd);
void th_rsbs(int rd, int rn, expr_t imm);
void th_extend(int op, int rm, int rd);
void th_rev(int op, int rm, int rd);

/* loads and stores */
void th_ldst(int mnem, int rd, int rn, int rm, int regform, expr_t imm);
void th_ldr_lit(int mnem, int rd, expr_t e);
void th_ldr_label(int mnem, int rd, expr_t e);
void th_adr(expr_t e, int rd);
void th_ltorg(void);
void th_thumb_func(void);

/* misc */
void th_push(int mask, int bad);
void th_multiple(int load, int rn, int mask, int bad);
void th_pop(int mask, int bad);
void th_hint(int n);
void th_imm16(int base, expr_t e);
void th_mrs(int rd, int sysm);
void th_msr(int sysm, int rn);
void th_barrier(int val);
void th_cps(int im, int flag);

/* control flow */
void th_b(expr_t e);
void th_bcond(int cond, expr_t e);
void th_bl(expr_t e);
void th_bx(int rm, int link);
