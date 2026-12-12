/*
 * AVR (ATmega328P, avr5) assembler: declarations.
 *
 * The encoders live in mach5.c (compiled as part of comm8.c, after the
 * grammar), the grammar in mach4.c.  Register numbers are always 0..31.
 *
 * Every encoder that reports a range error does so only in PASS_3: in the
 * earlier passes a symbol may still be undefined, and `serror' ends the
 * current pass, so an early complaint would report a wrong line.
 */
#define RCSID1 "$Id$"

/* instruction emitters */
void avr_emit2(int hw);
void avr_emit4(int hw1, int hw2);

/* operand shapes */
void avr_movrr(int opc, int rd, int rr);	/* OP rd,rr: the split r field */
void avr_one(int opc, int rd);			/* one-register forms */
void avr_none(int hw);				/* no-operand forms */
void avr_imm8(int opc, int rd, expr_t e);	/* LDI, ANDI, ...: 8-bit K */
void avr_ser(int rd);				/* ser = ldi rd,0xff */
void avr_cbr(int rd, expr_t e);			/* cbr = andi rd,~K */
void avr_lo8(int opc, int fn, int rd, expr_t e);	/* immediate with lo8/hi8 */
void avr_adiw(int opc, int rd, expr_t e);	/* adiw/sbiw r24-r30, 0..63 */
void avr_movw(int rd, int rr);
void avr_in(int rd, expr_t e);
void avr_out(expr_t e, int rd);
void avr_sbi(int opc, expr_t a, expr_t bit);	/* sbi/cbi/sbic/sbis */
void avr_bitreg(int opc, int rd, expr_t bit);	/* sbrc/sbrs/bst/bld */
void avr_bset(int opc, expr_t n);		/* bset/bclr 0..7 */
void avr_branch(int opc, expr_t e);		/* brbs/brbc and the aliases */
void avr_branchs(int opc, int bit, expr_t e);	/* brbs/brbc bit,target */
void avr_rjmp(int opc, expr_t e);		/* rjmp/rcall: 12-bit word */
void avr_call(int opc, expr_t e);		/* jmp/call: 22-bit word */

/* memory operands: ptr is 0 for X, 1 for Y, 2 for Z; mode 0 plain,
 * 1 post-increment, 2 pre-decrement */
void avr_ldst(int store, int ptr, int mode, int rd);
void avr_ldd(int store, int ptr, int rd, expr_t q);
void avr_lds(int store, int rd, expr_t e);
void avr_lpm(int rd, int ptr, int mode);
int mref_ptr(int v);
int mref_mode(int v);
void avr_data(int size, int fn, expr_t e);	/* .data1 hi8(x), .data2 pm(x) */
