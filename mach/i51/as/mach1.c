/*
 * 8051 assembler: declarations.
 */
#define RCSID1 "$Id$"

/* Operand-free register names, as token values. */
#define RA	0
#define RC	1
#define RAB	2
#define RDPTR	3
#define RPC	4

void chk_a(int);
int ri(int);
void emit_abs16(expr_t);
void emit_byte_expr(expr_t);
void rbranch(int, int, int, expr_t*, expr_t);
void abs11(int, expr_t);
