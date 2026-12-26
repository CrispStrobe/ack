/*
 * Thumb (ARMv6-M) assembler: tokens.
 *
 * Values carried by the tokens:
 *   SHIFT     0 lsl, 1 lsr, 2 asr
 *   ALU       the op field of the data-processing register form
 *   LDST      0 ldr, 1 str, 2 ldrb, 3 strb, 4 ldrh, 5 strh, 6 ldrsb, 7 ldrsh
 *   EXTEND    0 sxth, 1 sxtb, 2 uxth, 3 uxtb
 *   REV       0 rev, 1 rev16, 3 revsh
 *   BCOND     condition code in bits 3..0 of the instruction
 *   SPECIAL   the SYSm field of mrs/msr
 *   BARRIER   low halfword of dmb/dsb/isb
 *   CPSF      0 i, 1 f (the interrupt mask of cpsid/cpsie)
 *
 * One token per mnemonic spelling: the operand shapes select the encoding,
 * because a word may only appear once in the keyword table.
 */
#define RCSID2 "$Id$"

%token <y_word> REG
%token <y_word> SHIFT
%token <y_word> ALU
%token <y_word> LDST
%token <y_word> EXTEND
%token <y_word> REV
%token <y_word> SPECIAL
%token <y_word> BARRIER
%token <y_word> ZSY
%token <y_word> HINT
%token <y_word> BCOND
%token <y_word> CPSI
%token <y_word> CPSF
%token <y_word> ADD
%token <y_word> ADDS
%token <y_word> SUB
%token <y_word> MOVS
%token <y_word> MOV
%token <y_word> CMP
%token <y_word> NEG
%token <y_word> RSBS
%token <y_word> ADR
%token <y_word> B
%token <y_word> BL
%token <y_word> BX
%token <y_word> BLX
%token <y_word> BKPT
%token <y_word> SVC
%token <y_word> MRS
%token <y_word> MSR
%token <y_word> PUSH
%token <y_word> LDSTM
%token <y_word> POP
%token <y_word> LTORG
%token <y_word> THUMBFUNC
