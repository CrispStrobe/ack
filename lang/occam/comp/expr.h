/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#define E_NODE	0
#define E_VAR	1	/* Variable *or* channel */
#define E_CONST	2
#define E_TABLE	3
#define E_BTAB	4
#define E_NOW	5
#define E_IO	6
#define E_CALL	7

struct table {
	struct table	*next;
	long	val;
};

struct expr;
struct par_list;
struct symbol;

struct expr_list {
	struct expr_list	*next;
	struct expr *arg;
};

struct expr {
	short kind;
	short type;
	int arr_siz;
	union {
		struct {
			int op;
			struct expr *left, *right;
		} node;

		struct symbol *var;

		long cst;

		int tab;

		struct {
			int out;
			struct expr *chan;
			struct expr_list *args;
		} io;

		struct {
			struct expr *c_proc;
			struct expr_list *c_args;
		} call;
	} u;
};

struct expr * new_node(int op, struct expr *left, struct expr *right, int byte);
struct expr * new_var(struct symbol *var);
struct expr * new_const(long cst);
struct expr * new_table(int kind, struct table *tab);
struct expr * new_now(void);
struct expr * new_io(int out, struct expr *chan, struct expr_list *args);
struct expr * new_call(struct expr *proc, struct expr_list *args);
struct expr * copy_const(struct expr *e);
void table_add(struct table ***aapt, long val);
void expr_list_add(struct expr_list ***aaelp, struct expr *arg);
void check_param(struct par_list **aform, struct expr *act, int *err);
void check_io(int out, struct expr *arg);
void check_wait(struct expr *e);
void destroy(struct expr *e);
void used(struct expr *e);
void check_literal(struct expr *e);
int constant(struct expr *e);

#define valueless(e)		(((e)->type&T_TYPE)==T_VOID)
#define valued(e)		(((e)->type&T_TYPE)==T_VALUE)
#define input_process(e)	((e)->kind==E_IO && !(e)->u.io.out)
#define arr_constant(e)		((e)->kind==E_TABLE || (e)->kind==E_BTAB)
