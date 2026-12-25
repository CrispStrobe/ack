/* Arguments in registers, only with the option -r.
 *
 * A function _f takes its arguments from the stack. With -r it also has the
 * entry _f.r, which takes the first four words in R0 to R3. A call with at
 * most four words of arguments uses this entry. All others, calls through a
 * pointer among them, use _f, so that code without -r and code in assembly
 * can call every function.
 *
 *	_f:	LDMIA R12,{R0,R1}
 *	_f.r:	..
 *
 * If the function needs its arguments in memory, as printf does, _f.r pushes
 * the registers and calls _f. It is not known how many are arguments. The
 * others are above them on the stack, where the function does not look.
 *
 * The name of that entry in the output is .r__f, as a name has no '.' in it. In
 * a line of the function the call has the number of words that are loaded:
 * BAL.L _f.r2 uses R0 and R1. */
#include <ctype.h>
#include "fn_internal.h"

enum {
	WORDS = 4,
	FIRST = 8,		/* the first argument is [R13,#8] */
	LONGEST = 100		/* name in a call */
};

static bool enabled;
static char current[MAXTEXT];	/* the function, or nothing */
static enum { STACK, REGISTERS, BOTH } form;
static int words;		/* that _f loads for _f.r */

/* for the table */
bool function_arguments(void)
{
	return enabled;
}

void function_option(const char *s)
{
	if (strcmp(s, "-r") == 0)
		enabled = true;
	else {
		fprintf(stderr, "top: unknown option %s\n", s);
		exit(1);
	}
}

/* setjmp() keeps the place of its caller, which must not be a small piece of
 * code that has returned. The start-up code can be older than main(). */
static bool only_stack(const char *name)
{
	/* these need their arguments in memory */
	static const char *const variable[] = {
		"_printf", "_fprintf", "_sprintf", "_snprintf", "_scanf", "_fscanf", "_sscanf", 0
	};

	if (armfn_find(name, variable) >= 0)
		return true;
	return strstr(name, "setjmp") != 0 || strstr(name, "longjmp") != 0
	    || strncmp(name, "_Cs", 3) == 0	/* .csa: it jumps */
	    || strcmp(name, "_main") == 0 || strcmp(name, "__m_a_i_n") == 0;
}

/* The words in registers of a call of name.rN, or 0 */
int armfn_register_words(const char *name)
{
	size_t n = strlen(name);

	return *name != '.' && n > 3 && name[n - 3] == '.' && name[n - 2] == 'r'
	    && name[n - 1] >= '1' && name[n - 1] <= '0' + WORDS ? name[n - 1] - '0' : 0;
}

/* A call as it is written */
void armfn_args_print(const struct line *l)
{
	printf("BAL.L .r_%.*s\n", (int) strlen(l->target) - 3, l->target);
}

/* The names that other modules can see */
static char *names;
static size_t nameslength, namessize;

static void export(const char *name)
{
	size_t n = strlen(name) + 1;

	if (nameslength + n > namessize) {
		namessize = 2 * (nameslength + n);
		names = realloc(names, namessize);
		if (names == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(names + nameslength, name, n);
	nameslength += n;
}

static bool exported(const char *name)
{
	size_t i;

	for (i = 0; i < nameslength; i += strlen(names + i) + 1)
		if (strcmp(names + i, name) == 0)
			return true;
	return false;
}

/* A line outside a function: a label that can be the start of one is kept
 * until the next line. False if the line must be written. */
bool armfn_args_label(const char *s)
{
	size_t n = strcspn(s, "\n");
	char name[MAXTEXT + 16];

	if (!enabled)
		return false;
	if (sscanf(s, ".extern %79s", name) == 1 || sscanf(s, ".define %79s", name) == 1)
		export(name);
	if ((*s != '_' && !isalpha((unsigned char) *s)) || n < 2 || s[n - 1] != ':'
	    || n >= sizeof current)
		return false;
	memcpy(current, s, n - 1);
	current[n - 1] = '\0';
	return true;
}

/* What follows the label is not a function. */
void armfn_args_other(void)
{
	if (*current != '\0')
		printf("%s:\n", current);
	*current = '\0';
}

/* The function has been changed or not: write its label. */
void armfn_args_begin(bool improved)
{
	if (*current == '\0')
		return;
	if (!improved)
		form = BOTH;
	if (only_stack(current))
		form = STACK;
	if (form != STACK && exported(current))
		printf(".define .r_%s\n", current);
	printf("%s:\n", current);
	if (form == REGISTERS) {
		if (words == 1)
			printf("LDR R0,[R12]\n");
		else if (words > 1)
			printf("LDMIA R12,{R0%s%s%s}\n", words > 1 ? ",R1" : "",
			    words > 2 ? ",R2" : "", words > 3 ? ",R3" : "");
		printf(".r_%s:\n", current);
	}
}

void armfn_args_end(void)
{
	if (*current != '\0' && form == BOTH)
		printf(".r_%s:\nSTMFD R12<,{R0,R1,R2,R3,R14}\nBAL.L %s\n"
		    "ADD R12,R12,#16\nLDMFD R12<,{R15}\n", current, current);
	*current = '\0';
	form = STACK;
	words = 0;
}

/* The pushes of lists in the block before line i are easier to handle as
 * single registers. Other steps look for the lists, so all others stay.
 * Returns the new number of line i. */
static int single_pushes(int i)
{
	int k, r;
	unsigned regs;
	char s[MAXTEXT];

	for (k = i - 1; k >= 0 && !armfn_ends_block(&armfn_line[k]); k--) {
		if (armfn_line[k].kind != PUSH || armfn_line[k].nregs < 3)
			continue;
		regs = armfn_line[k].uses & ~(unsigned) BIT(SP);
		if (regs & ~(unsigned) (BIT(SP) - 1))
			continue;
		i += armfn_line[k].nregs - 2;
		armfn_erase(k);
		/* the lowest register has the lowest address */
		for (r = 0; r < SP; r++)
			if (regs & BIT(r)) {
				sprintf(s, "STMFD R12<,{R%d}", r);
				armfn_insert(k, s);
			}
	}
	return i;
}

/* The peephole optimizer makes "drop a word, push R" a store. */
static void drop_and_push(void)
{
	int i, k;
	char s[MAXTEXT], t[2 * MAXTEXT];

	for (i = 0; i + 1 < armfn_nlines; i++) {
		if (armfn_line[i].kind != CALL || armfn_line[i].target[0] == '.')
			continue;
		for (k = i + 1; k < armfn_nlines && !armfn_ends_block(&armfn_line[k])
		    && !((armfn_line[k].defs | armfn_line[k].uses) & BIT(SP)); k++)
			;
		if (k < armfn_nlines && armfn_line[k].kind == STORE && armfn_line[k].reg[0] < SP) {
			sprintf(s, "STR R%d,[R12]", armfn_line[k].reg[0]);
			armfn_print(&armfn_line[k], t);
			if (strcmp(s, t) != 0)
				continue;
			sprintf(s, "STMFD R12<,{R%d}", armfn_line[k].reg[0]);
			armfn_set(&armfn_line[k], s);
			armfn_insert(i + 1, "ADD R12,R12,#4");
		}
	}
	armfn_analyze();
}

/* Calls: load the arguments into registers. How many there are is not known
 * here, but at least they are dropped after the call: neither the EM optimizer
 * nor the table joins a drop with a reservation. It can be more, if arguments
 * of earlier calls are dropped as well. */
static void calls(void)
{
	int i, k;
	long long bytes;
	char s[2 * MAXTEXT];

	drop_and_push();
	for (i = 0; i + 1 < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];

		if (l->kind != CALL || *l->target == '.' || only_stack(l->target)
		    || strlen(l->target) > LONGEST || !armfn_is(&armfn_line[i + 1], "ADD", 2)
		    || armfn_line[i + 1].reg[0] != SP || armfn_line[i + 1].reg[1] != SP
		    || !armfn_number(&armfn_line[i + 1], &bytes) || bytes <= 0
		    || bytes > 4 * WORDS || bytes % 4 != 0)
			continue;
		sprintf(s, "BAL.L %s.r%d", l->target, (int) (bytes / 4));
		armfn_set(l, s);
		armfn_erase(i + 1);
		i = single_pushes(i);
		for (k = 0; k < bytes / 4; k++) {
			sprintf(s, "LDMFD R12<,{R%d}", k);
			armfn_insert(i++, s);
		}
	}
	armfn_analyze();
}

/* The end of a function drops everything. */
static void last_drops(void)
{
	int i;

	for (i = 0; i + 1 < armfn_nlines; i++)
		if (armfn_is(&armfn_line[i], "ADD", 2) && armfn_line[i].reg[0] == SP
		    && armfn_line[i].reg[1] == SP && armfn_is(&armfn_line[i + 1], "MOV", 2)
		    && armfn_line[i + 1].reg[0] == SP && armfn_line[i + 1].reg[1] == FP)
			armfn_erase(i--);
	armfn_analyze();
}

/* MOV Ra,Rb without a shift */
static bool plain_copy(const struct line *l)
{
	return armfn_is(l, "MOV", 2) && l->reg[0] < SP && l->reg[1] < SP && strchr(l->text, '#') == 0
	    && strstr(l->text, ",LS") == 0 && strstr(l->text, ",AS") == 0;
}

/* A copy of a register that is there already */
static void same_copies(void)
{
	int i, k;

	for (i = 0; i < armfn_nlines; i++) {
		int a, b;

		if (!plain_copy(&armfn_line[i]) || armfn_line[i].conditional)
			continue;
		a = armfn_line[i].reg[0];
		b = armfn_line[i].reg[1];
		for (k = i + 1; k < armfn_nlines && !armfn_ends_block(&armfn_line[k]); k++) {
			if (plain_copy(&armfn_line[k]) && !armfn_line[k].conditional
			    && ((armfn_line[k].reg[0] == a && armfn_line[k].reg[1] == b)
				|| (armfn_line[k].reg[0] == b && armfn_line[k].reg[1] == a))) {
				armfn_erase(k--);
				continue;
			}
			if (armfn_line[k].defs & (BIT(a) | BIT(b)))
				break;
		}
	}
	armfn_analyze();
}

/* The argument that a line loads or stores, or -1. *size: how many bytes.
 * *other is set if the line uses the arguments in another way. */
static int argument(const struct line *l, int *size, bool *other)
{
	long long offset;
	int bytes = 0;

	*size = 0;
	if (l->kind == CALL || !((l->uses | l->defs) & BIT(FP)))
		return -1;
	if ((l->kind == LOAD || l->kind == STORE) && l->nregs == 2 && l->reg[1] == FP
	    && l->reg[0] < SP) {
		if (armfn_word(l, l->kind, &offset))
			bytes = 4;
		else
			bytes = armfn_part(l, &offset);
	}
	if (bytes != 0) {
		if (offset < 0)
			return -1;
		if (offset < FIRST || offset >= FIRST + 4 * WORDS || (offset - FIRST) % 4 != 0) {
			*other = true;
			return -1;
		}
		*size = bytes;
		return (offset - FIRST) / 4;
	}
	/* the end of the function, and the address of a local variable */
	if (l->kind == RETURN || (armfn_is(l, "MOV", 2) && l->reg[0] == SP)
	    || (armfn_is(l, "SUB", 2) && l->reg[0] != FP && l->reg[0] != SP
		&& armfn_number(l, &offset) && offset > 0))
		return -1;
	*other = true;
	return -1;
}

/* A load of a part of a word, from register r */
static void take_part(int i, int r)
{
	char s[MAXTEXT];
	const char *op = armfn_line[i].text;
	int d = armfn_line[i].reg[0];
	bool sign = strncmp(op, "LDRS", 4) == 0;
	int shift = strncmp(op, "LDR.B", 5) == 0 || strncmp(op, "LDRSB", 5) == 0 ? 24 : 16;

	if (!sign && shift == 24) {
		sprintf(s, "AND R%d,R%d,#255", d, r);
		armfn_set(&armfn_line[i], s);
		return;
	}
	sprintf(s, "MOV R%d,R%d,LSL#%d", d, r, shift);
	armfn_set(&armfn_line[i], s);
	sprintf(s, "MOV R%d,R%d,%s#%d", d, d, sign ? "ASR" : "LSR", shift);
	armfn_insert(i + 1, s);
}

/* The function takes its arguments in registers, if it only loads and stores
 * them. An argument that does not stay in its register until it is used gets
 * another one, or a new local variable if there is none. */
static bool parameters(struct frame *f)
{
	static const int order[] = { 10, 9, 7, 6, 5, 4 };
	enum { NOWHERE = -1, MEMORY = -2 };
	int home[WORDS], count[WORDS] = { 0 }, where[WORDS];
	int stored[WORDS] = { 0 };	/* bytes, if less than a word */
	int i, k, a, size, n = 0;
	long long locals = f->locals;
	bool other = false, keep = true, need[WORDS] = { false }, memory[WORDS] = { false };
	unsigned saved = f->saved, touched = f->saved, defs = 0, now = 0;
	char s[2 * MAXTEXT], *p;

	if (armfn_marked)
		return false;
	for (i = f->body; i < armfn_nlines; i++) {
		const struct line *l = &armfn_line[i];

		a = argument(l, &size, &other);
		if (other || (l->kind == CALL && strstr(l->target, "setjmp") != 0))
			return false;
		if (armfn_ends_block(l))
			keep = false;
		if (a >= 0) {
			if (a + 1 > n)
				n = a + 1;
			count[a]++;
			if (!keep || l->kind == STORE || (now & BIT(a)))
				need[a] = true;
			/* After a store of a part, the rest of a register is not
			 * that of the word. A loop could come back. */
			if (l->kind == STORE ? !keep && (size < 4 || stored[a] != 0)
			    : stored[a] != 0 && size > stored[a])
				memory[a] = true;
			if (l->kind == STORE)
				stored[a] = size == 4 ? 0 : stored[a] == 0 || size < stored[a] ? size : stored[a];
		}
		now |= l->defs;
		defs |= l->defs;
		touched |= l->defs | l->uses;
	}
	for (a = 0; a < n; a++) {
		home[a] = NOWHERE;
		if (need[a])
			home[a] = !memory[a] && !(defs & BIT(a)) ? a : MEMORY;
	}
	/* registers first for those that are used most */
	for (k = 0; k < (int) (sizeof order / sizeof *order); k++) {
		int most = -1;

		if (touched & BIT(order[k]))
			continue;
		for (a = 0; a < n; a++)
			if (home[a] == MEMORY && !memory[a] && (most < 0 || count[a] > count[most]))
				most = a;
		if (most < 0)
			break;
		home[most] = order[k];
		saved |= BIT(order[k]);
	}
	for (a = 0; a < n; a++)
		if (home[a] == MEMORY) {
			locals += 4;
			where[a] = locals;
		}
	/* a load of two bytes has an offset of eight bits */
	if (locals != f->locals && (locals > 255 || locals % 4 != 0))
		return false;
	if ((locals != f->locals || saved != f->saved) && !armfn_balanced(f))
		return false;
	for (i = f->body; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];
		int r;

		a = argument(l, &size, &other);
		if (a < 0)
			continue;
		if (home[a] == MEMORY) {
			armfn_print(l, s);
			p = strchr(s, '#');
			sprintf(p, "#-%d]", where[a]);
			armfn_set(l, s);
			continue;
		}
		r = home[a] >= 0 ? home[a] : a;
		if (size < 4 && l->kind == LOAD) {
			take_part(i, r);
			continue;
		}
		if (l->kind == STORE)
			sprintf(s, "MOV R%d,R%d", r, l->reg[0]);
		else
			sprintf(s, "MOV R%d,R%d", l->reg[0], r);
		if (l->reg[0] == r)
			armfn_erase(i--);
		else
			armfn_set(l, s);
	}
	armfn_analyze();
	if (locals != f->locals || saved != f->saved)
		armfn_new_frame(f, locals, saved);
	for (a = n - 1; a >= 0; a--) {
		if (home[a] == MEMORY)
			sprintf(s, "STR R%d,[R13,#-%d]", a, where[a]);
		else if (home[a] >= 0 && home[a] != a)
			sprintf(s, "MOV R%d,R%d", home[a], a);
		else
			continue;
		armfn_insert(f->body, s);
	}
	armfn_analyze();
	words = n;
	return true;
}

/* Does the function use a fifth word? Then its arguments are always on the
 * stack: a call drops all of them. */
static bool more_arguments(void)
{
	long long offset;
	int i;

	for (i = 0; i < armfn_nlines; i++) {
		const struct line *l = &armfn_line[i];

		if ((l->kind == LOAD || l->kind == STORE) && l->nregs == 2 && l->reg[1] == FP
		    && (armfn_word(l, l->kind, &offset) || armfn_part(l, &offset) != 0)
		    && offset >= FIRST + 4 * WORDS)
			return true;
	}
	return false;
}

void armfn_arguments(struct frame *f)
{
	int before;

	form = STACK;
	words = 0;
	if (!enabled || *current == '\0')
		return;
	if (more_arguments())
		form = STACK;
	else
		form = !only_stack(current) && parameters(f) ? REGISTERS : BOTH;
	calls();
	last_drops();
	do {
		before = armfn_nlines;
		armfn_push_and_pop();
	} while (armfn_nlines != before);
	same_copies();
}

/* Pushes and pops that are left can have lists again. */
void armfn_lists(void)
{
	int i, k;
	char s[2 * MAXTEXT];

	if (!enabled)
		return;
	for (i = 0; i + 1 < armfn_nlines; i++) {
		struct line *l = &armfn_line[i], *m = &armfn_line[i + 1];
		unsigned a = 0, b = 0;

		if (l->kind != m->kind || (l->kind != PUSH && l->kind != POP))
			continue;
		for (k = 1; k < l->nregs; k++)
			a |= BIT(l->reg[k]);
		for (k = 1; k < m->nregs; k++)
			b |= BIT(m->reg[k]);
		/* what is pushed last, or popped first, has the lowest address */
		if (l->kind == PUSH ? a <= b || (a & -a) <= b : b <= a || (b & -b) <= a)
			continue;
		sprintf(s, "%s R12<,{", l->kind == PUSH ? "STMFD" : "LDMFD");
		armfn_list(s + strlen(s), a | b);
		armfn_set(l, s);
		armfn_erase(i + 1);
		i--;
	}
	armfn_analyze();
}
