/*
 * 8051 assembler: grammar. Operand forms follow the Intel MCS-51
 * instruction set: Rn, @Ri, direct (an expression), #immediate, bit
 * addresses (an expression), and the registers a, c, ab, dptr, pc.
 */
#define RCSID4 "$Id$"

operation
	:	NOOP
			{ emit1($1); }

	/* add, addc, subb: a, <src> */
	|	ALU SREG ',' RN
			{ chk_a($2); emit1($1 + 8 + $4); }
	|	ALU SREG ',' expr
			{ chk_a($2); emit1($1 + 5); emit_byte_expr($4); }
	|	ALU SREG ',' '@' RN
			{ chk_a($2); emit1($1 + 6 + ri($5)); }
	|	ALU SREG ',' '#' expr
			{ chk_a($2); emit1($1 + 4); emit_byte_expr($5); }

	/* orl, anl, xrl: a, <src> | dir, a | dir, #imm | c, [/]bit */
	|	LOGIC SREG ',' RN
			{ chk_a($2); emit1($1 + 8 + $4); }
	|	LOGIC SREG ',' expr
			{	if ($2 == RC) {
					if ($1 == 0x60) serror("xrl has no carry form");
					emit1($1 == 0x40 ? 0x72 : 0x82);
				} else {
					chk_a($2);
					emit1($1 + 5);
				}
				emit_byte_expr($4);
			}
	|	LOGIC SREG ',' '/' expr
			{	if ($2 != RC || $1 == 0x60) serror("bad operand");
				emit1($1 == 0x40 ? 0xa0 : 0xb0);
				emit_byte_expr($5);
			}
	|	LOGIC SREG ',' '@' RN
			{ chk_a($2); emit1($1 + 6 + ri($5)); }
	|	LOGIC SREG ',' '#' expr
			{ chk_a($2); emit1($1 + 4); emit_byte_expr($5); }
	|	LOGIC expr ',' SREG
			{ chk_a($4); emit1($1 + 2); emit_byte_expr($2); }
	|	LOGIC expr ',' '#' expr
			{ emit1($1 + 3); emit_byte_expr($2); emit_byte_expr($5); }

	/* inc, dec */
	|	INCDEC SREG
			{	if ($2 == RA) emit1($1 + 4);
				else if ($2 == RDPTR && $1 == 0) emit1(0xa3);
				else serror("bad operand");
			}
	|	INCDEC RN
			{ emit1($1 + 8 + $2); }
	|	INCDEC expr
			{ emit1($1 + 5); emit_byte_expr($2); }
	|	INCDEC '@' RN
			{ emit1($1 + 6 + ri($3)); }

	|	MULDIV SREG
			{ if ($2 != RAB) serror("operand must be ab"); emit1($1); }
	|	DA SREG
			{ chk_a($2); emit1($1); }
	|	ROT SREG
			{ chk_a($2); emit1($1); }

	/* clr, cpl: a | c | bit */
	|	CLRCPL SREG
			{	if ($2 == RA) emit1($1);
				else if ($2 == RC) emit1($1 == 0xe4 ? 0xc3 : 0xb3);
				else serror("bad operand");
			}
	|	CLRCPL expr
			{ emit1($1 == 0xe4 ? 0xc2 : 0xb2); emit_byte_expr($2); }
	|	SETB SREG
			{ if ($2 != RC) serror("bad operand"); emit1(0xd3); }
	|	SETB expr
			{ emit1(0xd2); emit_byte_expr($2); }

	/* mov */
	|	MOV SREG ',' RN
			{ chk_a($2); emit1(0xe8 + $4); }
	|	MOV SREG ',' expr
			{	if ($2 == RA) emit1(0xe5);
				else if ($2 == RC) emit1(0xa2);
				else serror("bad operand");
				emit_byte_expr($4);
			}
	|	MOV SREG ',' '@' RN
			{ chk_a($2); emit1(0xe6 + ri($5)); }
	|	MOV SREG ',' '#' expr
			{	if ($2 == RA) { emit1(0x74); emit_byte_expr($5); }
				else if ($2 == RDPTR) { emit1(0x90); emit_abs16($5); }
				else serror("bad operand");
			}
	|	MOV RN ',' SREG
			{ chk_a($4); emit1(0xf8 + $2); }
	|	MOV RN ',' expr
			{ emit1(0xa8 + $2); emit_byte_expr($4); }
	|	MOV RN ',' '#' expr
			{ emit1(0x78 + $2); emit_byte_expr($5); }
	|	MOV expr ',' SREG
			{	if ($4 == RA) emit1(0xf5);
				else if ($4 == RC) emit1(0x92);
				else serror("bad operand");
				emit_byte_expr($2);
			}
	|	MOV expr ',' RN
			{ emit1(0x88 + $4); emit_byte_expr($2); }
	|	MOV expr ',' expr
			{ emit1(0x85); emit_byte_expr($4); emit_byte_expr($2); }
	|	MOV expr ',' '@' RN
			{ emit1(0x86 + ri($5)); emit_byte_expr($2); }
	|	MOV expr ',' '#' expr
			{ emit1(0x75); emit_byte_expr($2); emit_byte_expr($5); }
	|	MOV '@' RN ',' SREG
			{ chk_a($5); emit1(0xf6 + ri($3)); }
	|	MOV '@' RN ',' expr
			{ emit1(0xa6 + ri($3)); emit_byte_expr($5); }
	|	MOV '@' RN ',' '#' expr
			{ emit1(0x76 + ri($3)); emit_byte_expr($6); }

	/* movc a, @a+dptr | @a+pc */
	|	MOVC SREG ',' '@' SREG '+' SREG
			{	chk_a($2); chk_a($5);
				if ($7 == RDPTR) emit1(0x93);
				else if ($7 == RPC) emit1(0x83);
				else serror("bad operand");
			}
	/* movx */
	|	MOVX SREG ',' '@' RN
			{ chk_a($2); emit1(0xe2 + ri($5)); }
	|	MOVX SREG ',' '@' SREG
			{ chk_a($2); if ($5 != RDPTR) serror("bad operand"); emit1(0xe0); }
	|	MOVX '@' RN ',' SREG
			{ chk_a($5); emit1(0xf2 + ri($3)); }
	|	MOVX '@' SREG ',' SREG
			{ chk_a($5); if ($3 != RDPTR) serror("bad operand"); emit1(0xf0); }

	|	PUSHPOP expr
			{ emit1($1); emit_byte_expr($2); }
	|	XCH SREG ',' RN
			{ chk_a($2); emit1(0xc8 + $4); }
	|	XCH SREG ',' expr
			{ chk_a($2); emit1(0xc5); emit_byte_expr($4); }
	|	XCH SREG ',' '@' RN
			{ chk_a($2); emit1(0xc6 + ri($5)); }
	|	XCHD SREG ',' '@' RN
			{ chk_a($2); emit1(0xd6 + ri($5)); }

	/* jumps and calls */
	|	AJMPCALL expr
			{ abs11($1, $2); }
	|	DWBE expr
			{ emit_abs16($2); }
	|	LJMPCALL expr
			{ emit1($1); emit_abs16($2); }
	|	JMP expr
			{ emit1(0x02); emit_abs16($2); }
	|	JMP '@' SREG '+' SREG
			{ chk_a($3); if ($5 != RDPTR) serror("bad operand"); emit1(0x73); }
	|	CALL expr
			{ emit1(0x12); emit_abs16($2); }
	|	SJMP expr
			{ rbranch(0x80, -1, 0, (expr_t*)0, $2); }
	|	CONDJ expr
			{ rbranch($1, $1 ^ 0x10, 0, (expr_t*)0, $2); }
	|	BITJ expr ',' expr
			{ rbranch($1, $1 == 0x10 ? -1 : $1 ^ 0x10, 1, &$2, $4); }
	|	CJNE SREG ',' expr ',' expr
			{ chk_a($2); rbranch(0xb5, -1, 1, &$4, $6); }
	|	CJNE SREG ',' '#' expr ',' expr
			{ chk_a($2); rbranch(0xb4, -1, 1, &$5, $7); }
	|	CJNE RN ',' '#' expr ',' expr
			{ rbranch(0xb8 + $2, -1, 1, &$5, $7); }
	|	CJNE '@' RN ',' '#' expr ',' expr
			{ rbranch(0xb6 + ri($3), -1, 1, &$6, $8); }
	|	DJNZ RN ',' expr
			{ rbranch(0xd8 + $2, -1, 0, (expr_t*)0, $4); }
	|	DJNZ expr ',' expr
			{ rbranch(0xd5, -1, 1, &$2, $4); }
	;
