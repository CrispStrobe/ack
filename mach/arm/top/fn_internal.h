/* Internal shared definitions for the ARM whole-function optimizer passes. */
#ifndef MACH_ARM_TOP_FN_INTERNAL_H
#define MACH_ARM_TOP_FN_INTERNAL_H

#include <ctype.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "function.h"

#define MAXREGS 20	/* register names in one line */
#define MAXTEXT 160
#define MAXLINES 20000

#define BIT(r)	(1u << (r))
#define FLAGS	BIT(16)
#define SCRATCH	(BIT(0) | BIT(1) | BIT(2) | BIT(3) | BIT(8))
#define SAVED	(BIT(4) | BIT(5) | BIT(6) | BIT(7) | BIT(9) | BIT(10))
#define SP	12
#define FP	13
#define LR	14
#define PC	15

enum kind { ALU, COMPARE, LOAD, STORE, PUSH, POP, BRANCH, CALL, RETURN, LABEL };

struct line
{
	char text[MAXTEXT];	/* a register is the character 1 + its index */
	enum kind kind;
	int nregs;
	int reg[MAXREGS];
	bool def[MAXREGS];	/* else it is used */
	bool conditional;
	bool table;		/* the jump of a switch and its branches */
	unsigned defs, uses;	/* with FLAGS */
	unsigned live;		/* after the line */
	char target[MAXTEXT];	/* of a branch, or the name of a label */
	int to;			/* the line of the target */
};

struct frame
{
	int body;		/* the first line after the prologue */
	unsigned saved;		/* register variables */
	long long locals;
};

/* Shared function IR state owned by function.c */
extern struct line *armfn_line;
extern int armfn_nlines, armfn_size;
extern char (*armfn_cases)[16];
extern int armfn_ncases, armfn_casesize, armfn_tables;
extern bool armfn_three;
extern bool armfn_marked;
extern const char *const armfn_conditions[];
extern const char *const armfn_inverse[];

/* fn_parse.c: instruction parsing, printing, mutation, and liveness */
int armfn_find(const char *s, const char *const *list);
void armfn_print(const struct line *l, char *out);
void armfn_masks(struct line *l);
bool armfn_parse(const char *s, struct line *l);
void armfn_set(struct line *l, const char *s);
void armfn_insert(int at, const char *s);
void armfn_erase(int at);
bool armfn_is(const struct line *l, const char *op, int nregs);
bool armfn_number(const struct line *l, long long *n);
bool armfn_legal(const struct line *l);
bool armfn_analyze(void);
bool armfn_ends_block(const struct line *l);

/* fn_reg.c: register lifetime, copies, load reuse, and stack peepholes */
int armfn_last_use(int i, int r);
bool armfn_rename_value(int i, int last, int from, int to);
bool armfn_modified(int i, int last, int r);
void armfn_save(int from, int to);
void armfn_restore(int from, int to);
bool armfn_computes(const struct line *l);
bool armfn_remove_copies(void);
void armfn_join_pushes(void);
bool armfn_word(const struct line *l, enum kind kind, long long *offset);
int armfn_part(const struct line *l, long long *offset);
void armfn_reuse_loads(void);
bool armfn_named(const struct line *l, char *name, long long *offset);
bool armfn_free_since(int at, int i, int r);
void armfn_push_and_pop(void);
void armfn_combine(void);
void armfn_pack(void);

/* fn_loop.c: loop hoisting, loop rotation, conditional execution, and joins */
void armfn_loops(unsigned saved);
void armfn_rotate(void);
int armfn_entry(int first, int last);
int armfn_references(int to);
void armfn_conditional(void);
void armfn_joins(void);

/* fn_arith.c: constants, magic division, narrow stores, and control folding */
bool armfn_symbol(const struct line *l, char *name, long long *offset);
void armfn_find_constant(const char *s);
void armfn_constant_loads(void);
int armfn_put(int at, const char *s);
bool armfn_loads_number(const struct line *l, long long *n);
int armfn_size_of(unsigned long n);
bool armfn_outcome(const struct line *b, long long n, long long m, bool *taken);
int armfn_number_from(int at, int r, long long *n);
void armfn_multiples(void);
void armfn_list(char *s, unsigned regs);
void armfn_divisions(void);
void armfn_narrow_stores(void);
void armfn_known_tests(void);
void armfn_known_branches(void);
void armfn_small_numbers(void);
void armfn_zeros(void);
void armfn_unused_labels(void);

/* fn_frame.c: frame elimination, stack drops, shortening, and tail sharing */
bool armfn_prologue(struct frame *f);
void armfn_save_registers(struct frame *f, unsigned saved);
void armfn_new_frame(struct frame *f, long long locals, unsigned saved);
bool armfn_has_loop(void);
bool armfn_balanced(const struct frame *f);
void armfn_small_frame(struct frame *f);
void armfn_drop_later(const struct frame *f);
void armfn_shorten(void);
bool armfn_switches(void);
void armfn_ranges(void);
void armfn_repeated_numbers(void);
void armfn_share_tails(void);
bool armfn_steps(const struct line *l, long long *n);
bool armfn_test_and_branch(int i, long long *n, char *condition);
bool armfn_same_line(const struct line *a, const struct line *b);

/* fn_late.c: steps, counts, repeated loads, and values in free registers */
void armfn_negations(void);
void armfn_later_steps(void);
void armfn_only_counts(void);
void armfn_count_down(void);
void armfn_equal_parts(void);
void armfn_loaded_before_branch(void);
void armfn_same_tests(void);
void armfn_park(const struct frame *f);

/* fn_args.c: arguments in registers */
int armfn_register_words(const char *name);
bool armfn_args_label(const char *s);
void armfn_args_other(void);
void armfn_args_print(const struct line *l);
void armfn_args_begin(bool improved);
void armfn_args_end(void);
void armfn_arguments(struct frame *f);
void armfn_lists(void);
void armfn_find_tails(void);
bool armfn_print_tail(int i);

/* fn_verify.c: post-pass structural and CFG invariant verifier */
bool armfn_verify(const char *stage, bool check_parse);

#endif
