/*
 * 8051 assembler: tokens.
 */
#define RCSID2 "$Id$"

%token <y_word> RN
%token <y_word> SREG
%token <y_word> NOOP
%token <y_word> ALU
%token <y_word> LOGIC
%token <y_word> INCDEC
%token <y_word> MULDIV
%token <y_word> DA
%token <y_word> CLRCPL
%token <y_word> SETB
%token <y_word> ROT
%token <y_word> MOV
%token <y_word> MOVC
%token <y_word> MOVX
%token <y_word> PUSHPOP
%token <y_word> XCH
%token <y_word> XCHD
%token <y_word> AJMPCALL
%token <y_word> LJMPCALL
%token <y_word> JMP
%token <y_word> CALL
%token <y_word> SJMP
%token <y_word> CONDJ
%token <y_word> BITJ
%token <y_word> CJNE
%token <y_word> DJNZ
%token <y_word> DWBE
