/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
struct symbol;
struct expr;
union type_info;

struct replicator {	/* Info transferred from rep_init to rep_test */
	int counter;
	int BEGIN;
	int END;
};

void rep_init(struct symbol *v, struct expr *e1, struct expr *e2, struct replicator *r_info);
void rep_test(struct symbol *v, struct expr *e1, struct expr *e2, struct replicator *r_info);

void code_val(struct expr *e);
void code_addr(struct expr *e);
void code_void(struct expr *e);
void code_assignment(struct expr *e);
void code_input(struct expr *e);
void code_any(struct expr *e, int *NO);
void code_output(struct expr *e);

void code_bool(struct expr *e, int pos, int *T, int *F);
#define positive 1	/* Use positive logic for boolean expression */
#define negative 0	/* Use negative logic, i.e. 0 = true */

void epilogue(struct symbol *proc);
void prologue(struct symbol *proc);
void leader(void);
void header(void);
void trailer(void);

void chan_init(union type_info *info, int arr_siz);
