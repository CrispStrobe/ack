/* The Cortex-M optimizer: thumb.c reads and writes, flow.c works on jumps,
 * values.c on registers and constants, frame.c on the stack. */
#ifndef THUMB_TOP_H
#define THUMB_TOP_H

#include <stdbool.h>
#include <stdint.h>

enum kind
{
	LABEL,
	LDRC,		/* ldr rd, =sym+imm; sym can be missing */
	MOVI,		/* movs rd, #imm */
	MOV,		/* mov rd, rm; movs if setflags */
	ADD3,		/* adds rd, rn, rm */
	SUB3,		/* subs rd, rn, rm */
	ADDI,		/* adds rd, rn, #imm; subs if imm < 0 */
	NEGS,		/* rsbs rd, rm, #0 */
	MVNS,		/* mvns rd, rm */
	ALU,		/* name rd, rm: rd = rd op rm */
	SHIFTI,		/* name rd, rm, #imm */
	SHIFTR,		/* name rd, rm */
	EXTEND,		/* name rd, rm */
	CMPI,		/* cmp rn, #imm */
	CMPR,		/* cmp rn, rm; name: cmp, cmn or tst */
	LOAD,		/* name rd, [rn, #imm] */
	STORE,
	LOADX,		/* name rd, [rn, rm] */
	STOREX,
	LOADM,		/* ldmia rn!, {regs}: only join_words() makes these */
	STOREM,
	ADDH,		/* add rd, rm: no flags */
	SPADJ,		/* add sp, #imm; sub if imm < 0 */
	ADDSP,		/* add rd, sp, #imm */
	PUSH,
	POP,
	CALL,		/* bl sym */
	CALLR,		/* blx rm */
	JUMP,		/* b label */
	BRANCH,		/* b<cond> label */
	RETURN,		/* pop {..., pc} */
	JUMPR,		/* bx rm */
	POOL,		/* the constants come here */
	SKIPPOOL	/* the same, with a jump around it */
};

enum { FP = 7, SP = 13, LR = 14, PC = 15 };

#define BIT(r)		(1u << (r))
#define NZ		BIT(16)
#define CV		BIT(17)
#define FLAGS		(NZ | CV)
#define LOW		0xffu
#define ALL		(0x7fffu | FLAGS)

struct insn
{
	enum kind kind;
	int rd, rn, rm;		/* -1: none */
	int32_t imm;
	const char *name;	/* the instruction, for kinds with several */
	const char *sym;	/* CALL, LDRC */
	int label;		/* LABEL, JUMP, BRANCH */
	int cond;
	unsigned regs;		/* PUSH, POP, RETURN, LOADM, STOREM */
	bool setflags;
	int size;		/* layout() */
	/* masks() */
	unsigned use, def, kill;
	unsigned live;		/* after it: liveness() */
	int sp;			/* SP - FP before it: stack_depth() */
};

struct label
{
	const char *name;	/* 0: made here */
	bool entry;		/* its address is used */
	int at;			/* index_labels() */
	int uses;
};

#define UNKNOWN_SP	INT32_MIN

extern struct insn *code;
extern int ncode;
extern struct label *labels;
extern int nlabels;

struct insn new_insn(enum kind, int rd, int rn, int rm, int32_t imm);
void insert(int at, struct insn);
void delete(int at);		/* only marks it: compact() */
bool deleted(int at);
bool compact(void);
int new_label(void);

void masks(struct insn *);
void index_labels(void);
void liveness(void);
void stack_depth(void);
bool ends_block(const struct insn *);	/* nothing falls through it */

bool clean_jumps(void);
bool order_blocks(void);
bool improve_values(void);
bool share_addresses(void);
bool remove_dead(void);
bool test_bits(void);
bool join_moves(void);
bool join_stack(void);
bool delay_pushes(void);
bool improve_slots(void);
bool drop_saves(void);
bool drop_frame_pointer(void);
extern bool frame_dropped;	/* R7 is a register like R4 */
extern int locals_size, spills_size, saved_size;
int argument_words(int *place);
void take_arguments(int words, const int *place);
bool call_drops(int at, int words);
void pass_arguments(void);
int register_entry(const char *name, const char **entry, const int **place);
void use_negatives(void);
void join_words(void);
void choose_constants(void);
void place_constants(void);
void layout(int start);

#endif
