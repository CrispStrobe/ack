/*
 * AVR (ATmega328P, avr5) assembler: tokens.
 *
 * Values carried by the tokens:
 *   REG      register number 0..31
 *   PTR      pointer register: 0 X, 1 Y, 2 Z
 *   RRR      opcode base of the two-register form (add, adc, ..., cpse)
 *   PSEUDO   opcode base of a one-register pseudo (lsl, rol, tst, clr)
 *   ONEOP    opcode of a one-register instruction (com, inc, push, ...)
 *   NOOP     the complete halfword of an instruction without operands
 *   IMM8     opcode base of the "K in both nibbles" forms (ldi, andi, ...)
 *   PSEUD8   opcode base of ser/sbr/cbr
 *   ADDIW    opcode of adiw/sbiw
 *   IOBIT    opcode of sbi/cbi/sbic/sbis
 *   BITREG   opcode of sbrc/sbrs/bst/bld
 *   BSET     opcode of bset/bclr (the bit number is the operand)
 *   SREGN    the complete halfword of sec/clc/... (no operand)
 *   BRANCH   opcode base including the 3-bit status-bit field
 *   RJUMP    rjmp/rcall opcode (the 12-bit offset is the operand)
 *   XCALL    jmp/call opcode (the 22-bit word address is the operand)
 *   LDDIR    .dataN kind for the hi8()/pm() operator (see avr_data)
 *   LOFN     lo8, hi8, pm_lo8, pm_hi8, pm
 *
 * One token per mnemonic spelling: the operand shapes select the encoding,
 * because a keyword may appear only once in the keyword table.
 */
#define RCSID2 "$Id$"

%token <y_word> REG
%token <y_word> PTR
%token <y_word> RRR
%token <y_word> PSEUDO
%token <y_word> ONEOP
%token <y_word> NOOP
%token <y_word> IMM8
%token <y_word> PSEUD8
%token <y_word> SER
%token <y_word> CBR
%token <y_word> ADDIW
%token <y_word> IOBIT
%token <y_word> BITREG
%token <y_word> BSET
%token <y_word> SREGN
%token <y_word> BRANCH
%token <y_word> RJUMP
%token <y_word> XCALL
%token <y_word> LOFN
%token MOVW
%token INOP
%token OUTOP
%token LDOP
%token STOP
%token LDOPD
%token STOPD
%token LDSOP
%token STSOP
%token LPMOP
%token <y_word> IJPOP
%type <y_word> mref
%type <y_expr> imm
