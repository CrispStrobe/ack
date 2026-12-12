/*
 * AVR (ATmega328P, avr5) assembler: grammar.
 *
 * Syntax is the GNU as AVR subset that the code generator and the platform
 * startup files use:
 *
 *      ldi r24, 42             ldi r24, lo8(sym)      ldi r24, hi8(sym)
 *      mov r24, r18            movw r24, r18          adiw r28, 8
 *      add r24, r22            adc r25, r23           cp r24, r22
 *      ld r24, Y               ld r24, Y+             ld r24, -Y
 *      ldd r24, Y+5            std Y+5, r24           st X, r24
 *      lds r24, 0x0100         sts 0x0100, r24        lpm r0, Z+
 *      in r28, 0x3d            out 0x3e, r29          sbi 0x05, 5
 *      push r28                pop r29                ret
 *      rjmp label              breq label             call far
 *
 * There is no `#' on immediates (GNU as for AVR does not use one) but it is
 * accepted so that hand-written sources in the usual ACK style assemble.
 *
 * `ld' also takes the displacement form (`ld r0, Y+5') because GNU as treats
 * `ld' and `ldd' as synonyms; the encoding is the one of LDD.
 */
#define RCSID4 "$Id$"

operation
	/* one-register forms */
	:	PSEUDO REG
			{ avr_movrr($1, $2, $2); }
	|	ONEOP REG
			{ avr_one($1, $2); }
	|	NOOP
			{ avr_none($1); }
	|	IJPOP
			{ avr_none($1); }
	|	SREGN
			{ avr_none($1); }
	|	SER REG
			{ avr_ser($2); }

	/* two-register forms and the immediate forms */
	|	RRR REG ',' REG
			{ avr_movrr($1, $2, $4); }
	|	MOVW REG ',' REG
			{ avr_movw($2, $4); }
	|	IMM8 REG ',' imm
			{ avr_imm8($1, $2, $4); }
	|	PSEUD8 REG ',' imm
			{ avr_imm8($1, $2, $4); }
	|	CBR REG ',' imm
			{ avr_cbr($2, $4); }
	|	IMM8 REG ',' LOFN '(' expr ')'
			{ avr_lo8($1, $4, $2, $6); }
	|	ADDIW REG ',' imm
			{ avr_adiw($1, $2, $4); }

	/* i/o, bit and status-register forms */
	|	INOP REG ',' imm
			{ avr_in($2, $4); }
	|	OUTOP imm ',' REG
			{ avr_out($2, $4); }
	|	IOBIT imm ',' imm
			{ avr_sbi($1, $2, $4); }
	|	BITREG REG ',' imm
			{ avr_bitreg($1, $2, $4); }
	|	BSET imm
			{ avr_bset($1, $2); }

	/* control flow */
	|	BRANCH imm
			{ avr_branch($1, $2); }
	|	BRANCH imm ',' imm
			{ avr_branchs($1, (int)$2.val & 7, $4); }
	|	RJUMP imm
			{ avr_rjmp($1, $2); }
	|	XCALL imm
			{ avr_call($1, $2); }

	/* memory operands */
	|	LDOP REG ',' mref
			{ avr_ldst(0, mref_ptr($4), mref_mode($4), $2); }
	|	STOP mref ',' REG
			{ avr_ldst(1, mref_ptr($2), mref_mode($2), $4); }
	|	LDOP REG ',' PTR '+' imm
			{ avr_ldd(0, $4, $2, $6); }
	|	STOP PTR '+' imm ',' REG
			{ avr_ldd(1, $2, $6, $4); }
	|	LDOPD REG ',' PTR '+' imm
			{ avr_ldd(0, $4, $2, $6); }
	|	STOPD PTR '+' imm ',' REG
			{ avr_ldd(1, $2, $6, $4); }
	|	LDSOP REG ',' imm
			{ avr_lds(0, $2, $4); }
	|	STSOP imm ',' REG
			{ avr_lds(1, $4, $2); }
	|	LPMOP
			{ avr_none(0x95c8); }
	|	LPMOP REG ',' mref
			{ avr_lpm($2, mref_ptr($4), mref_mode($4)); }

	/* a data word whose value is a code word address or one of its bytes */
	|	DATA LOFN '(' expr ')'
			{ avr_data($1, $2, $4); }
	;

imm	:	expr
	|	'#' expr
			{ $$ = $2; }
	;

mref	:	PTR
			{ $$ = ($1 << 2) | 0; }
	|	PTR '+'
			{ $$ = ($1 << 2) | 1; }
	|	'-' PTR
			{ $$ = ($2 << 2) | 2; }
	;
