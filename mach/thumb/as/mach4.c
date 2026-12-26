/*
 * Thumb (ARMv6-M) assembler: grammar.
 *
 * Syntax is the GNU unified-syntax subset the Thumb code generator and the
 * platform startup files use:
 *
 *      movs r0, #42            adds r0, r1, #7        subs r0, #3
 *      ldr r0, [r1, #4]        ldr r0, [sp, #4]       ldr r0, [r1, r2]
 *      ldr r0, [pc, #8]        ldr r0, =symbol        ldr r0, label
 *      adr r0, label
 *      push {r4-r7, lr}        pop {r4-r7, pc}
 *      ldmia r0, {r1, r2}      stmia r0, {r1-r3}: these change r0
 *      bl label                bne label              bx lr
 *      mrs r0, primask         msr primask, r0        dmb sy
 *      svc #1                  bkpt 0xab              cpsid i
 *
 * `.ltorg` places the literal pool for the `ldr rd, =expr` instructions seen
 * since the previous `.ltorg` (or the start of the section).  There is no
 * automatic pool placement: the pool is emitted where the programmer asks
 * for it, which keeps the layout under the control of the code generator.
 */
#define RCSID4 "$Id$"

operation
	:	/* shifts */
	 	SHIFT REG ',' REG ',' '#' expr
			{ th_shift_imm($1, $7, $4, $2); }
	|	SHIFT REG ',' REG
			{ th_shift_reg($1, $4, $2); }

	/* add / subtract / compare / move */
	|	ADD REG ',' '#' expr
			{ th_add_imm8($2, $5); }
	|	ADD REG ',' REG
			{ th_high(0, $2, $4); }
	|	ADD REG ',' REG ',' '#' expr
			{ th_add3_imm($2, $4, $7); }
	|	ADD REG ',' REG ',' REG
			{ th_add3($2, $4, $6); }
	|	ADDS REG ',' '#' expr
			{ th_adds_imm8($2, $5); }
	|	ADDS REG ',' REG ',' '#' expr
			{ th_adds_imm3($2, $4, $7); }
	|	ADDS REG ',' REG ',' REG
			{ th_adds_reg($2, $4, $6); }
	|	SUB REG ',' '#' expr
			{ th_sub_imm8($2, $5); }
	|	SUB REG ',' REG ',' '#' expr
			{ th_sub_imm3($2, $4, $7); }
	|	SUB REG ',' REG ',' REG
			{ th_sub_reg($2, $4, $6); }
	|	MOVS REG ',' '#' expr
			{ th_movs_imm($2, $5); }
	|	MOVS REG ',' REG
			{ th_movs_reg($2, $4); }
	|	MOV REG ',' REG
			{ th_high(2, $2, $4); }
	|	CMP REG ',' '#' expr
			{ th_cmp_imm($2, $5); }
	|	CMP REG ',' REG
			{ th_cmp_reg($2, $4); }
	|	ALU REG ',' REG
			{ th_alu($1, $4, $2); }
	|	NEG REG ',' REG
			{ th_neg($4, $2); }
	|	RSBS REG ',' REG ',' '#' expr
			{ th_rsbs($2, $4, $7); }
	|	EXTEND REG ',' REG
			{ th_extend($1, $4, $2); }
	|	REV REG ',' REG
			{ th_rev($1, $4, $2); }

	/* loads and stores */
	|	LDST REG ',' '=' expr
			{ th_ldr_lit($1, $2, $5); }
	|	LDST REG ',' id_fb
			{	expr_t e;

				e.val = load($4);
				e.typ = $4->i_type & ~S_EXT;
				th_ldr_label($1, $2, e);
			}
	|	LDST REG ',' '[' REG ']'
			{ th_ldst($1, $2, $5, -1, 0, th_zero); }
	|	LDST REG ',' '[' REG ',' REG ']'
			{ th_ldst($1, $2, $5, $7, 1, th_zero); }
	|	LDST REG ',' '[' REG ',' '#' expr ']'
			{ th_ldst($1, $2, $5, -1, 0, $8); }
	|	ADR REG ',' expr
			{ th_adr($4, $2); }

	/* stack */
	|	PUSH	{ rl_mask = 0; rl_bad = 0; }
		reglist
			{ th_push(rl_mask, rl_bad); }
	|	POP	{ rl_mask = 0; rl_bad = 0; }
		reglist
			{ th_pop(rl_mask, rl_bad); }

	|	LDSTM REG ','	{ rl_mask = 0; rl_bad = 0; }
		reglist
			{ th_multiple($1, $2, rl_mask, rl_bad); }

	/* hints, exceptions, system registers */
	|	HINT
			{ th_hint($1); }
	|	BKPT '#' expr
			{ th_imm16(0xbe00, $3); }
	|	BKPT expr
			{ th_imm16(0xbe00, $2); }
	|	SVC '#' expr
			{ th_imm16(0xdf00, $3); }
	|	SVC expr
			{ th_imm16(0xdf00, $2); }
	|	MRS REG ',' SPECIAL
			{ th_mrs($2, $4); }
	|	MSR SPECIAL ',' REG
			{ th_msr($2, $4); }
	|	BARRIER
			{ th_barrier($1); }
	|	BARRIER ZSY
			{ th_barrier($1); }
	|	CPSI CPSF
			{ th_cps($1 ? 0 : 1, $2); }	/* cpsie has the IM bit clear */

	/* control flow */
	|	B expr
			{ th_b($2); }
	|	BCOND expr
			{ th_bcond($1, $2); }
	|	BL expr
			{ th_bl($2); }
	|	BX REG
			{ th_bx($2, 0); }
	|	BLX REG
			{ th_bx($2, 1); }

	/* directives */
	|	LTORG
			{ th_ltorg(); }
	|	THUMBFUNC
			{ th_thumb_func(); }
	;

reglist	:	'{' regitems '}'
	;

regitems
	:	regitem
	|	regitems ',' regitem
	;

regitem	:	REG
			{ if ($1 < 0 || $1 > 15) rl_bad = 1; else rl_mask |= 1 << $1; }
	|	REG '-' REG
			{	int i;
				if ($1 < 0 || $3 > 15 || $1 > $3)
					rl_bad = 1;
				else
					for (i = $1; i <= $3; i++)
						rl_mask |= 1 << i;
			}
	;
