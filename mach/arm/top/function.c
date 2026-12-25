/* Optimize a whole ARM function.
 *
 * The peephole optimizer gives its output to function_line(), which collects
 * the lines of a function. If every line is one that this file knows, the
 * function is improved with the registers' lifetimes:
 *
 * - what is the same each time is computed before a loop, not in it;
 * - copies between registers disappear, MUL and ADD become MLA;
 * - a division by a constant becomes a multiplication;
 * - instructions that a branch skips become conditional;
 * - the test of a loop goes to its end;
 * - small constants of two words come from the instructions, not from memory;
 * - a branch that depends on a known number goes straight to its target;
 * - a function gets no frame pointer if the stack pointer is known everywhere,
 *   and without calls it uses registers that need not be saved.
 *
 * A switch ends with a jump to an address from a table. The jump is kept with a
 * branch to each label of the tables after it, which is not written: all
 * conditional but the last. So these branches must stay as they are.
 *
 * All other functions are written as they came.
 *
 * R12 is the stack pointer and R13 the frame pointer. R0-R3, R8, R11 and R14
 * can change in a call. The assembler puts the address in R11 to store in a
 * variable, and constants that do not fit in an instruction, see uses_r11().
 */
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

static struct line *line;
static int nlines, size;
static char *raw;		/* the lines as they came */
static size_t rawlength, rawsize;
static char *aside;		/* constants between the lines */
static size_t asidelength, asidesize;
static bool collecting, unknown, constants;
static bool marked;		/* uses a volatile variable */
static char (*cases)[16];	/* the labels in tables */
static int ncases, casesize, tables;
static bool three;		/* a result in R0, R1 and R2 is possible */

static const char *const conditions[] = {
	"EQ", "NE", "CS", "CC", "HS", "LO", "MI", "PL", "VS", "VC", "HI", "LS",
	"GE", "LT", "GT", "LE", 0
};
static const char *const inverse[] = {
	"NE", "EQ", "CC", "CS", "LO", "HS", "PL", "MI", "VC", "VS", "LS", "HI",
	"LT", "GE", "LE", "GT", 0
};

static int find(const char *s, const char *const *list)
{
	int i;

	for (i = 0; list[i] != 0; i++)
		if (strcmp(s, list[i]) == 0)
			return i;
	return -1;
}

/* Text and registers */

static void print(const struct line *l, char *out)
{
	const char *s;

	for (s = l->text; *s; s++)
		if (*s <= MAXREGS)
			out += sprintf(out, "R%d", l->reg[*s - 1]);
		else
			*out++ = *s;
	*out = '\0';
}

/* Does the assembler need R11 for this instruction? It takes another register,
 * and destroys it, if R11 is an operand: legal() does not allow that. */
static bool uses_r11(const struct line *l)
{
	const char *p;
	unsigned long n;
	int i;

	if (l->kind == STORE)
		return strchr(l->text, '[') == 0;
	if ((l->kind != ALU && l->kind != COMPARE)
	    || strncmp(l->text, "MOV", 3) == 0 || strncmp(l->text, "MVN", 3) == 0
	    || strncmp(l->text, "ADR ", 4) == 0)
		return false;
	p = strrchr(l->text, '#');
	if (p == 0 || (p > l->text + 4 && isupper((unsigned char) p[-1])))
		return false;	/* only registers, or LSL#n */
	if (!isdigit((unsigned char) p[1]) && p[1] != '-')
		return true;
	n = strtoll(p + 1, 0, 10) & 0xFFFFFFFFul;
	for (i = 0; i < 16; i++) {
		if (n <= 255)
			return false;
		n = (n << 2 | n >> 30) & 0xFFFFFFFFul;
	}
	return p[1] != '-' || strtoll(p + 1, 0, 10) < -255;
}

/* Routines of mach/arm/libem that take everything from the stack. The table
 * keeps nothing in a scratch register during a call of them. */
static bool stack_only(const char *name)
{
	static const char *const names[] = {
		".cai", ".los", ".sts", ".mli8", ".mlu8", ".dvi8", ".dvu8", ".rmi8", ".rmu8",
		".adf4", ".adf8", ".sbf4", ".sbf8", ".mlf4", ".mlf8", ".dvf4", ".dvf8",
		".ngf4", ".ngf8", ".cmf4", ".cmf8", ".fif4", ".fif8", ".fef4", ".fef8",
		".cff4", ".cff8", ".cfi", ".cfu", ".cif4", ".cif8", ".cuf4", ".cuf8", 0
	};

	return find(name, names) >= 0;
}

/* Compute the masks after a change of the registers. */
static void masks(struct line *l)
{
	int i;

	l->defs &= FLAGS;
	l->uses &= FLAGS;
	for (i = 0; i < l->nregs; i++) {
		if (l->def[i])
			l->defs |= BIT(l->reg[i]);
		if (!l->def[i] || l->conditional)
			l->uses |= BIT(l->reg[i]);
	}
	/* a list: the stack pointer is changed and used */
	if (l->kind == PUSH || l->kind == POP) {
		l->defs |= BIT(SP);
		l->uses |= BIT(SP);
	}
	if (uses_r11(l))
		l->defs |= BIT(11);
	/* a base register that is stepped */
	if ((l->kind == LOAD || l->kind == STORE) && strstr(l->text, "],") != 0)
		l->defs |= BIT(l->reg[1]);
	/* A C function finds everything on the stack. Assembly routines may not. */
	if (l->kind == CALL) {
		l->uses |= BIT(SP) | BIT(FP);
		/* names of eight characters or more have no '_' in front */
		if (l->target[0] != '.' || stack_only(l->target))
			l->defs |= SCRATCH | BIT(11) | BIT(LR);
		else if (strcmp(l->target, ".dvu") == 0 || strcmp(l->target, ".dvi") == 0)
			l->defs |= BIT(0) | BIT(1) | BIT(2) | BIT(3) | BIT(11) | BIT(LR);
		else
			l->uses |= SCRATCH | BIT(11);
	}
	if (l->kind == RETURN)
		l->uses |= BIT(0) | BIT(1) | BIT(SP) | (three ? BIT(2) : 0);
}

static bool parse(const char *s, struct line *l)
{
	static const char *const alu[] = {
		"MOV", "MVN", "ADD", "SUB", "RSB", "AND", "ORR", "EOR", "BIC", "ADC",
		"SBC", "RSC", "MUL", "MLA", "UMULL", "SMULL", "ADR", 0
	};
	static const char *const compare[] = { "CMP", "CMN", "TEQ", "TST", 0 };
	static const char *const load[] = { "LDR", "LDRH", "LDRSB", "LDRSH", 0 };
	static const char *const store[] = { "STR", "STRH", 0 };
	char word[MAXTEXT], op[8], back[2 * MAXTEXT], *p, *out;
	const char *start = s, *t;
	size_t n = strlen(s);
	int k = 0;

	memset(l, 0, sizeof *l);
	l->to = -1;
	if (n == 0 || n >= MAXTEXT - 1)
		return false;
	for (t = s; *t; t++)
		if (!isprint((unsigned char) *t))
			return false;

	if (s[n - 1] == ':') {
		if (*s != 'I' || strchr(s, ' ') != 0)
			return false;
		l->kind = LABEL;
		strcpy(l->text, s);
		memcpy(l->target, s, n - 1);
		return true;
	}

	t = strchr(s, ' ');
	if (t == 0 || t == s)
		return false;
	memcpy(word, s, t - s);
	word[t - s] = '\0';

	/* the jump of a switch, and a branch to one of its labels */
	if (strncmp(s, "MOV R15,R", 9) == 0) {
		l->kind = COMPARE;
		l->table = true;
		l->nregs = 1;
		l->reg[0] = atoi(s + 9);
		strcpy(l->text, "MOV R15,\1");
		masks(l);
		print(l, back);
		return l->reg[0] < SP && strcmp(back, s) == 0;
	}
	if (strcmp(word, "BTAB") == 0 || strcmp(word, "BLAST") == 0) {
		l->kind = BRANCH;
		l->table = true;
		l->conditional = word[1] == 'T';
		strcpy(l->text, s);
		strcpy(l->target, t + 1);
		return true;
	}

	/* branches */
	if (strcmp(word, "BAL.L") == 0 || strcmp(word, "BAL") == 0
	    || (word[0] == 'B' && find(word + 1, conditions) >= 0)) {
		strcpy(l->text, s);
		strcpy(l->target, t + 1);
		if (strcmp(word, "BAL.L") == 0) {
			l->kind = CALL;
			l->defs = FLAGS;
		} else {
			if (t[1] != 'I')
				return false;
			l->kind = BRANCH;
			l->conditional = strcmp(word, "BAL") != 0;
			l->uses = l->conditional ? FLAGS : 0;
		}
		masks(l);
		return true;
	}

	/* the instruction, a condition, .S or .B */
	p = strchr(word, '.');
	if (p != 0)
		*p++ = '\0';
	if (strlen(word) >= sizeof op)
		return false;
	strcpy(op, word);
	if (p != 0) {
		if (strcmp(p, "S") == 0)
			l->defs |= FLAGS;
		else if (find(p, conditions) >= 0) {
			l->conditional = true;
			l->uses |= FLAGS;
		} else if (strcmp(p, "B") != 0
		    || (strcmp(op, "LDR") != 0 && strcmp(op, "STR") != 0))
			return false;
	}
	if (find(op, alu) >= 0)
		l->kind = ALU;
	else if (find(op, compare) >= 0) {
		l->kind = COMPARE;
		l->defs |= FLAGS;
	} else if (find(op, load) >= 0)
		l->kind = LOAD;
	else if (find(op, store) >= 0)
		l->kind = STORE;
	else if (strcmp(op, "STMFD") == 0)
		l->kind = PUSH;
	else if (strcmp(op, "LDMFD") == 0)
		l->kind = POP;
	else
		return false;
	if (strcmp(op, "ADC") == 0 || strcmp(op, "SBC") == 0 || strcmp(op, "RSC") == 0)
		l->uses |= FLAGS;

	/* the operands */
	out = l->text;
	memcpy(out, s, t - s);
	out += t - s;
	for (s = t; *s;) {
		if (*s == 'R' && isdigit((unsigned char) s[1])
		    && !isalnum((unsigned char) s[-1]) && s[-1] != '_' && s[-1] != '.') {
			int r = strtol(s + 1, &p, 10);

			if (r > 15 || k == MAXREGS || isalnum((unsigned char) *p) || *p == '_')
				return false;
			l->reg[k++] = r;
			*out++ = k;
			s = p;
		} else
			*out++ = *s++;
	}
	*out = '\0';
	l->nregs = k;
	/* the address of a label: a branch can go there that is not seen */
	if (strcmp(op, "ADR") == 0 && start[strcspn(start, ",") + 1] == 'I')
		return false;
	if (k == 0 || l->text[t - start + 1] != 1)
		return false;

	if (l->kind == PUSH || l->kind == POP) {
		if (l->reg[0] != SP || strncmp(t + 1, "R12<,{", 6) != 0 || k < 2
		    || l->conditional)
			return false;
		if (l->kind == POP) {
			for (k = 1; k < l->nregs; k++) {
				l->def[k] = true;
				if (l->reg[k] == PC)
					l->kind = RETURN;
				if (l->reg[k] == SP)
					return false;
			}
		}
	} else if (l->kind == ALU || l->kind == LOAD) {
		l->def[0] = true;
		if (strcmp(op, "UMULL") == 0 || strcmp(op, "SMULL") == 0) {
			if (l->nregs != 4)
				return false;
			l->def[1] = true;
		}
		if (l->reg[0] == PC)
			return false;
	}
	/* [Rn]< and the program counter are not expected */
	if (l->kind != PUSH && l->kind != POP && l->kind != RETURN)
		for (k = 0; k < l->nregs; k++)
			if (l->reg[k] == PC)
				return false;
	if (l->kind != PUSH && l->kind != POP && l->kind != RETURN
	    && strchr(l->text, '<') != 0)
		return false;
	/* the stepped register is the second */
	if (strstr(l->text, "],") != 0 && (l->nregs != 2 || l->conditional))
		return false;
	masks(l);
	print(l, back);
	return strcmp(back, start) == 0;
}

static void set(struct line *l, const char *s)
{
	if (!parse(s, l)) {
		fprintf(stderr, "arm function optimizer: bad line %s\n", s);
		exit(1);
	}
}

static void insert(int at, const char *s)
{
	if (nlines == size) {
		size = size ? 2 * size : 256;
		line = realloc(line, size * sizeof *line);
		if (line == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memmove(line + at + 1, line + at, (nlines - at) * sizeof *line);
	nlines++;
	set(&line[at], s);
}

static void erase(int at)
{
	memmove(line + at, line + at + 1, (nlines - at - 1) * sizeof *line);
	nlines--;
}

/* Is it this instruction, with this number of registers? */
static bool is(const struct line *l, const char *op, int nregs)
{
	size_t n = strlen(op);

	return l->nregs == nregs && strncmp(l->text, op, n) == 0 && l->text[n] == ' ';
}

/* An ALU instruction whose last operand is #n */
static bool number(const struct line *l, long long *n)
{
	const char *p = strrchr(l->text, '#');
	char *end;

	if (p == 0 || p[-1] != ',')
		return false;
	*n = strtoll(p + 1, &end, 10);
	return end != p + 1 && *end == '\0';
}

/* Rd, Rm and shifts have limits in some instructions. */
static bool legal(const struct line *l)
{
	int i;

	if (uses_r11(l))
		for (i = 0; i < l->nregs; i++)
			if (l->reg[i] == 11)
				return false;
	if (strncmp(l->text, "MUL ", 4) == 0 || strncmp(l->text, "MLA ", 4) == 0)
		return l->reg[0] != l->reg[1];
	if (strncmp(l->text + 1, "MULL ", 5) == 0)
		return l->reg[0] != l->reg[1] && l->reg[0] != l->reg[3]
		    && l->reg[1] != l->reg[3];
	if ((l->kind == LOAD || l->kind == STORE) && strstr(l->text, "],") != 0)
		return l->reg[0] != l->reg[1];
	return true;
}

/* Lifetimes */

/* Find the targets and the live registers. False if a target is missing. */
static bool analyze(void)
{
	static int head[1024];
	static int *link, links;
	int i, k;
	bool changed;

	if (links < size) {
		links = size;
		link = realloc(link, links * sizeof *link);
		if (link == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	for (i = 0; i < 1024; i++)
		head[i] = -1;
#define HASH(s, h) { const char *q_; h = 0; for (q_ = s; *q_; q_++) h = h * 31 + (unsigned char) *q_; h %= 1024; }
	for (i = 0; i < nlines; i++) {
		unsigned h;

		line[i].live = 0;
		if (line[i].kind == LABEL) {
			HASH(line[i].target, h);
			link[i] = head[h];
			head[h] = i;
		}
	}
	for (i = 0; i < nlines; i++)
		if (line[i].kind == BRANCH) {
			unsigned h;

			HASH(line[i].target, h);
			for (k = head[h]; k >= 0; k = link[k])
				if (strcmp(line[k].target, line[i].target) == 0)
					break;
			if (k < 0)
				return false;
			line[i].to = k;
		}
	do {
		unsigned next = 0;	/* live before the next line */

		changed = false;
		for (i = nlines - 1; i >= 0; i--) {
			struct line *l = &line[i];
			unsigned out = 0;

			if (l->kind == BRANCH) {
				struct line *t = &line[l->to];

				out = t->live;	/* a label uses nothing */
				if (l->conditional)
					out |= next;
			} else if (l->kind != RETURN)
				out = next;
			if (out != l->live) {
				l->live = out;
				changed = true;
			}
			next = l->uses | (out & ~(l->conditional ? 0 : l->defs));
		}
	} while (changed);
	return true;
}

static bool ends_block(const struct line *l)
{
	return l->table || l->kind == BRANCH || l->kind == RETURN || l->kind == LABEL
	    || l->kind == CALL;
}

/* The value that line i puts in register r is only used in the same block.
 * Return the last line that uses it, or -1. */
static int last_use(int i, int r)
{
	int k, last = i;

	for (k = i + 1; k < nlines; k++) {
		struct line *l = &line[k];

		if (ends_block(l))
			break;
		if (l->uses & BIT(r)) {
			last = k;
			/* the order of a list matters */
			if ((l->kind == PUSH || l->kind == POP) && l->nregs > 2)
				return -1;
			if ((l->kind == LOAD || l->kind == STORE)
			    && strstr(l->text, "],") != 0 && l->reg[1] == r)
				return -1;
		}
		if ((l->defs & BIT(r)) && !l->conditional)
			return last;
		if (!(l->live & BIT(r)))
			return last;
	}
	return -1;
}

/* Give the value of line i, last used in line last, another register. */
static bool rename_value(int i, int last, int from, int to)
{
	int k, j;
	bool good = true;
	struct line *l;

	line[i].reg[line[i].kind == POP ? 1 : 0] = to;
	good = legal(&line[i]);
	for (k = i + 1; k <= last; k++) {
		l = &line[k];
		for (j = 0; j < l->nregs; j++)
			if (l->reg[j] == from && (!l->def[j] || l->conditional))
				l->reg[j] = to + 32;
		for (j = 0; j < l->nregs; j++)
			if (l->reg[j] >= 32)
				l->reg[j] -= 32;
		if (!legal(l))
			good = false;
	}
	for (k = i; k <= last; k++)
		masks(&line[k]);
	return good;
}

/* A conditional instruction changes the value of line i in register r. */
static bool modified(int i, int last, int r)
{
	int k;

	for (k = i + 1; k <= last; k++)
		if (line[k].conditional && (line[k].defs & BIT(r)))
			return true;
	return false;
}

static struct line *copy;
static int copies;

static void save(int from, int to)
{
	if (copies < to - from + 1) {
		copies = to - from + 1;
		copy = realloc(copy, copies * sizeof *copy);
		if (copy == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(copy, line + from, (to - from + 1) * sizeof *copy);
}

static void restore(int from, int to)
{
	memcpy(line + from, copy, (to - from + 1) * sizeof *copy);
}

/* Register to is not used from after line i up to line last, whose result may
 * be put there. */
static bool is_free(int i, int last, int to)
{
	int k;

	for (k = i; k <= last; k++) {
		if (k < last && (line[k].live & BIT(to)))
			return false;
		if (k > i && (line[k].uses & BIT(to)))
			return false;
		if (k > i && k < last && (line[k].defs & BIT(to)))
			return false;
	}
	return true;
}

/* A line that only computes one register */
static bool computes(const struct line *l)
{
	return (l->kind == ALU || (l->kind == LOAD && strstr(l->text, "],") == 0))
	    && !l->conditional && l->reg[0] < SP && l->defs == BIT(l->reg[0]);
}

/* A line that computes register r, or takes it from the stack */
static bool gives(const struct line *l, int r)
{
	return l->kind == POP ? l->nregs == 2 && l->reg[1] == r
	    : computes(l) && l->reg[0] == r;
}

/* MOV.c Rs,#a ; MOV.d Rs,#b, where d is the opposite of c */
static bool either_constant(int i, int r)
{
	char c[3] = "";
	int k;

	for (k = i; k < i + 2; k++)
		if (strncmp(line[k].text, "MOV.", 4) != 0 || line[k].nregs != 1
		    || line[k].reg[0] != r || line[k].text[6] != ' '
		    || strncmp(line[k].text + 8, ",#", 2) != 0)
			return false;
	memcpy(c, line[i].text + 4, 2);
	k = find(c, conditions);
	return k >= 0 && strncmp(line[i + 1].text + 4, inverse[k], 2) == 0;
}

/* Copies between registers */
static bool remove_copies(void)
{
	bool changed = false;
	int i, k, last;

	for (i = 0; i < nlines; i++) {
		struct line *l = &line[i];
		int d, s;

		if (computes(l) && (l->kind == ALU || !marked) && !(l->live & l->defs)) {
			erase(i--);
			analyze();
			changed = true;
			continue;
		}
		if (!is(l, "MOV", 2) || strlen(l->text) != 7)
			continue;
		d = l->reg[0];
		s = l->reg[1];
		if (d >= FP || s >= FP || d == SP || s == SP)
			continue;
		if (d == s) {
			erase(i--);
			analyze();
			changed = true;
			continue;
		}
		if (i >= 2 && !(l->live & BIT(s)) && either_constant(i - 2, s)) {
			for (k = i - 2; k < i; k++) {
				line[k].reg[0] = d;
				masks(&line[k]);
			}
			erase(i--);
			analyze();
			changed = true;
			continue;
		}
		/* s was computed in this block, and is not used after it: compute it
		 * in d */
		for (k = i - 1; k >= 0 && !ends_block(&line[k]); k--)
			if ((line[k].defs | line[k].uses) & BIT(d)
			    || line[k].defs & BIT(s))
				break;
		if (k >= 0 && !ends_block(&line[k]) && gives(&line[k], s)
		    && !(line[k].defs & BIT(d)) && (last = last_use(k, s)) >= i
		    && !modified(k, last, s)) {
			int j;

			for (j = i + 1; j <= last; j++)
				if (line[j].defs & BIT(d))
					break;
			if (j > last) {
				save(k, last);
				if (rename_value(k, last, s, d)) {
					erase(i--);
					analyze();
					changed = true;
					continue;
				}
				restore(k, last);
			}
		}
		/* use s where d is used */
		last = last_use(i, d);
		if (last > i && !modified(i, last, d)) {
			for (k = i + 1; k < last; k++)
				if (line[k].defs & BIT(s))
					break;
			if (k == last) {
				save(i, last);
				if (rename_value(i, last, d, s)) {
					erase(i--);
					analyze();
					changed = true;
					continue;
				}
				restore(i, last);
			}
		}
	}
	return changed;
}

/* [Rn] or [Rn,#n] of a whole word */
static bool word(const struct line *l, enum kind kind, long long *offset)
{
	const char *op = kind == LOAD ? "LDR \1,[\2" : "STR \1,[\2", *p;

	if ((kind != LOAD && kind != STORE) || l->kind != kind || l->conditional || l->nregs != 2
	    || strncmp(l->text, op, strlen(op)) != 0)
		return false;
	p = l->text + strlen(op);
	if (strcmp(p, "]") == 0)
		*offset = 0;
	else if (strncmp(p, ",#", 2) == 0 && p[strlen(p) - 1] == ']')
		*offset = atoll(p + 2);
	else
		return false;
	return true;
}

/* A load or store of a part of a word in the frame: the bytes, or 0 */
static int part(const struct line *l, long long *offset)
{
	static const char *const ops[] = {
		"LDR.B \1,[\2", "LDRSB \1,[\2", "STR.B \1,[\2",
		"LDRH \1,[\2", "LDRSH \1,[\2", "STRH \1,[\2", 0
	};
	const char *p;
	char *end;
	int i;

	if ((l->kind != LOAD && l->kind != STORE) || l->conditional
	    || l->nregs != 2 || l->reg[1] != FP || l->reg[0] >= SP)
		return 0;
	for (i = 0; ops[i] != 0; i++)
		if (strncmp(l->text, ops[i], strlen(ops[i])) == 0)
			break;
	if (ops[i] == 0)
		return 0;
	p = l->text + strlen(ops[i]);
	*offset = 0;
	if (strncmp(p, ",#", 2) == 0) {
		*offset = strtoll(p + 2, &end, 10);
		p = end;
	}
	return strcmp(p, "]") != 0 ? 0 : i < 3 ? 1 : 2;
}

/* The operand of a load or store of one word is a label with an offset. */
static bool named(const struct line *l, char *name, long long *offset)
{
	const char *s = l->text + 6, *p;
	char *end;

	if ((l->kind != LOAD && l->kind != STORE) || l->conditional || l->nregs != 1
	    || strncmp(l->text, l->kind == LOAD ? "LDR \1," : "STR \1,", 6) != 0
	    || (*s != '_' && !isalpha((unsigned char) *s)))
		return false;
	p = s + strcspn(s, "+-");
	memcpy(name, s, p - s);
	name[p - s] = '\0';
	for (*offset = 0; *p != '\0'; p = end) {
		*offset += strtoll(p, &end, 10);
		if (end == p || (*end != '\0' && *end != '+' && *end != '-'))
			return false;
	}
	return true;
}

/* A word or a part of one that is in a register: [Rn,#offset] or a name */
struct known {
	int base;		/* -1 for a name */
	char name[MAXTEXT];
	long long offset;
	int bytes, reg;
	int lost;		/* the line that changed the register, or 0 */
	char op[6];
};

/* Which memory does this load or store use? */
static bool place(const struct line *l, struct known *w)
{
	w->bytes = 4;
	w->lost = 0;
	w->name[0] = '\0';
	w->reg = l->reg[0];
	memcpy(w->op, l->text, 5);
	w->op[5] = '\0';
	if ((l->kind != LOAD && l->kind != STORE) || w->reg >= SP)
		return false;
	if (named(l, w->name, &w->offset)) {
		w->base = -1;
		return true;
	}
	w->base = l->reg[1];
	if (word(l, l->kind, &w->offset))
		return w->base != SP;
	/* only the frame */
	w->bytes = part(l, &w->offset);
	return w->bytes != 0;
}

static bool same_base(const struct known *a, const struct known *b)
{
	return a->base == b->base && strcmp(a->name, b->name) == 0;
}

/* Can the store in w change the value a? */
static bool may_change(const struct known *w, const struct known *a)
{
	if (same_base(w, a))
		return a->offset + a->bytes > w->offset && a->offset < w->offset + w->bytes;
	/* A name is not in the frame. A pointer can point to all. */
	return !((w->base == FP && a->base == -1) || (w->base == -1 && a->base == FP));
}

/* Register r has no value from before line at up to line i. */
static bool free_since(int at, int i, int r)
{
	int k;

	for (k = at - 1; k < i; k++)
		if (k < 0 || (line[k].live & BIT(r)) || (k >= at && (line[k].defs & BIT(r))))
			return false;
	return true;
}

/* A value of the memory that is still in a register is not loaded again. The
 * code generator marks a volatile variable, but only once in v += 1: a function
 * with a mark stays as it is.
 *
 * If something else is in the register by now, a copy is made before that,
 * provided that the register of the load is free since then. */
static void reuse_loads(void)
{
	enum { MAXKNOWN = 32 };
	static struct known known[MAXKNOWN], w;
	int i, k, m, n = 0, start = 0;
	char s[2 * MAXTEXT];

	if (marked)
		return;
	analyze();
	for (i = 0; i < nlines; i++) {
		struct line *l = &line[i];
		bool found;

		if (l->table || l->kind == LABEL || l->kind == CALL || l->kind == RETURN
		    || (l->kind == BRANCH && !l->conditional)) {
			n = 0;
			start = i + 1;
			continue;
		}
		found = place(l, &w);
		if (l->kind == LOAD && found) {
			for (k = -1, m = 0; m < n; m++)
				if (same_base(&known[m], &w) && known[m].offset == w.offset
				    && known[m].bytes == w.bytes
				    && (w.bytes == 4 || strcmp(w.op, known[m].op) == 0)
				    && (known[m].lost == 0 || free_since(known[m].lost, i, w.reg))
				    && (k < 0 || known[k].lost != 0))
					k = m;
			if (k >= 0 && known[k].lost == 0 && known[k].reg == w.reg) {
				erase(i--);
				analyze();
				continue;
			}
			if (k >= 0) {
				sprintf(s, "MOV R%d,R%d", w.reg, known[k].reg);
				if (known[k].lost != 0) {
					erase(i);
					insert(known[k].lost, s);
					analyze();
					/* the copy changes what is known: do this block again */
					i = start - 1;
					n = 0;
					continue;
				}
				set(l, s);
				analyze();	/* the register is used longer now */
				/* the copy does not say that it is a part */
				if (w.bytes < 4)
					found = false;
			}
		} else if (l->kind == STORE) {
			for (k = 0; k < n; k++)
				if (!found || may_change(&w, &known[k]))
					known[k--] = known[--n];
			/* a register can have more bits than the part that is stored */
			if (w.bytes < 4)
				found = false;
		}
		for (k = 0; k < n; k++)
			if (known[k].base >= 0 && (l->defs & BIT(known[k].base)))
				known[k--] = known[--n];
			else if (known[k].lost == 0 && (l->defs & BIT(known[k].reg)))
				known[k].lost = i;
		if (found && n < MAXKNOWN && !(w.base >= 0 && (l->defs & BIT(w.base))))
			known[n++] = w;
		/* a copy of a pointer points to the same */
		if (is(l, "MOV", 2) && strlen(l->text) == 7 && l->reg[0] < SP
		    && l->reg[0] != l->reg[1])
			for (k = n - 1; k >= 0 && n < MAXKNOWN; k--)
				if (known[k].base == l->reg[1]) {
					known[n] = known[k];
					known[n++].base = l->reg[0];
				}
	}
	analyze();
}

/* A push and a pop in the same block that only copy a register */
static void push_and_pop(void)
{
	int i, k, a, b;
	unsigned defs, uses;
	char s[2 * MAXTEXT];

	for (i = 0; i < nlines; i++) {
		if (line[i].kind != PUSH || line[i].nregs != 2 || line[i].reg[1] >= SP)
			continue;
		a = line[i].reg[1];
		defs = uses = 0;
		for (k = i + 1; k < nlines && !ends_block(&line[k])
		    && !((line[k].defs | line[k].uses) & BIT(SP)); k++) {
			defs |= line[k].defs;
			uses |= line[k].uses;
		}
		if (k >= nlines || line[k].kind != POP || line[k].nregs != 2)
			continue;
		b = line[k].reg[1];
		if (b >= SP)
			continue;
		sprintf(s, "MOV R%d,R%d", b, a);
		if (!(defs & BIT(a))) {
			set(&line[k], s);
			erase(i);
		} else if (!((defs | uses) & BIT(b))) {
			/* b has no other value that is used from here */
			set(&line[i], s);
			erase(k);
		} else
			continue;
		analyze();
	}
}

/* LDMFD R12<,{Ra} : LDMFD R12<,{Rb} in lines i and i + 1, where a > b: use
 * another register for one of the values. */
static bool order_pops(int i)
{
	int a = line[i].reg[1], b = line[i + 1].reg[1], r, last;

	last = last_use(i, a);
	if (last > i && !modified(i, last, a))
		for (r = b - 1; r >= 0; r--)
			if ((BIT(r) & SCRATCH) && is_free(i, last, r)) {
				save(i, last);
				if (rename_value(i, last, a, r))
					return true;
				restore(i, last);
			}
	last = last_use(i + 1, b);
	if (last > i + 1 && !modified(i + 1, last, b))
		for (r = a + 1; r <= 11; r++)
			if ((BIT(r) & (SCRATCH | BIT(11))) && is_free(i + 1, last, r)) {
				save(i + 1, last);
				if (rename_value(i + 1, last, b, r))
					return true;
				restore(i + 1, last);
			}
	return false;
}

/* Two or three instructions for which there is a shorter form */
static void combine(void)
{
	char s[2 * MAXTEXT];
	int i;
	long long n, m;

	for (i = 0; i + 1 < nlines; i++) {
		struct line *a = &line[i], *b = &line[i + 1], *c = &line[i + 2];
		int t = a->nregs ? a->reg[0] : -1;

		/* MOV Rt,#n : RSB Rd,Rt,#0 */
		if (is(a, "MOV", 1) && is(b, "RSB", 2) && b->reg[1] == t
		    && (b->reg[0] == t || !(b->live & BIT(t))) && b->reg[0] < SP
		    && number(a, &n) && number(b, &m) && m == 0 && n > 0) {
			sprintf(s, "MOV R%d,#%lld", b->reg[0], -n);
			set(a, s);
			erase(i + 1);
			i--;	/* a CMP can follow */
			analyze();
			continue;
		}
		/* MOV Rt,#-n : CMP Rx,Rt. The assembler makes it CMN. */
		if (is(a, "MOV", 1) && number(a, &n) && n < 0 && n >= -255
		    && is(b, "CMP", 2) && strlen(b->text) == 7 && b->reg[1] == t
		    && b->reg[0] != t && !(b->live & BIT(t))) {
			sprintf(s, "CMP R%d,#%lld", b->reg[0], n);
			set(a, s);
			erase(i + 1);
			analyze();
			continue;
		}
		/* LDR.B Rt,X : AND Rd,Rt,#255 */
		if (a->kind == LOAD && !a->conditional && strncmp(a->text, "LDR.B ", 6) == 0
		    && is(b, "AND", 2) && b->reg[1] == t && b->reg[0] < SP
		    && number(b, &n) && n == 255) {
			sprintf(s, "MOV R%d,R%d", b->reg[0], t);
			set(b, s);
			analyze();
			continue;
		}
		/* LDMFD R12<,{Ra} : LDMFD R12<,{Rb} */
		if (a->kind == POP && b->kind == POP && a->nregs == 2 && b->nregs == 2
		    && a->reg[1] < SP && b->reg[1] < SP
		    && (a->reg[1] < b->reg[1] || (a->reg[1] > b->reg[1] && order_pops(i)))) {
			sprintf(s, "LDMFD R12<,{R%d,R%d}", a->reg[1], b->reg[1]);
			set(a, s);
			erase(i + 1);
			analyze();
			continue;
		}
		/* MUL Rt,Rx,Ry : ADD Rd,Rn,Rt */
		if (is(a, "MUL", 3) && is(b, "ADD", 3) && strlen(b->text) == 9
		    && (b->reg[1] == t) != (b->reg[2] == t)
		    && (b->reg[0] == t || !(b->live & BIT(t)))) {
			int add = b->reg[1] == t ? b->reg[2] : b->reg[1];
			int x = a->reg[1], y = a->reg[2], d = b->reg[0];

			if (d == x) {
				x = y;
				y = d;
			}
			if (d != x && d < SP && add < SP) {
				sprintf(s, "MLA R%d,R%d,R%d,R%d", d, x, y, add);
				set(a, s);
				erase(i + 1);
				analyze();
				continue;
			}
		}
		/* sign extension of a byte before a comparison with 0 */
		if (i + 3 < nlines && is(a, "MOV", 2) && is(b, "MOV", 2) && is(c, "CMP", 1)
		    && strcmp(a->text + 7, ",LSL#24") == 0
		    && strcmp(b->text + 7, ",ASR#24") == 0
		    && b->reg[0] == t && b->reg[1] == t && c->reg[0] == t
		    && number(c, &n) && n == 0 && !(c->live & BIT(t))
		    && line[i + 3].kind == BRANCH && !(line[i + 3].live & FLAGS)
		    && (strncmp(line[i + 3].text, "BEQ ", 4) == 0
			|| strncmp(line[i + 3].text, "BNE ", 4) == 0)) {
			sprintf(s, "TST R%d,#255", a->reg[1]);
			set(a, s);
			erase(i + 2);
			erase(i + 1);
			analyze();
		}
	}
}

/* Use few registers for the values inside a block, to have some for loops. */
static void pack(void)
{
	static const int order[] = { 8, 3, 2, 1, 0 };
	int i, k, r, last;

	for (i = 0; i < nlines; i++) {
		if (!computes(&line[i]) && !(line[i].kind == LOAD && !line[i].conditional))
			continue;
		r = line[i].reg[0];
		if (!(BIT(r) & SCRATCH) || (last = last_use(i, r)) <= i)
			continue;
		for (k = 0; order[k] != r; k++)
			if (is_free(i, last, order[k])) {
				save(i, last);
				if (rename_value(i, last, r, order[k])) {
					analyze();
					break;
				}
				restore(i, last);
			}
	}
}

/* Loops */

static bool same_value(const struct line *a, const struct line *b)
{
	int k;

	for (k = 1; k < a->nregs; k++)
		if (k >= b->nregs || a->reg[k] != b->reg[k])
			return false;
	return a->nregs == b->nregs && strcmp(a->text, b->text) == 0;
}

/* Lines first to last are a loop. If it is only entered from the line before
 * it, return the place for what should be done once. */
static int entry(int first, int last)
{
	int i, from = -1;

	for (i = 0; i < nlines; i++)
		if ((i < first || i > last) && line[i].kind == BRANCH
		    && line[i].to >= first && line[i].to <= last) {
			if (from >= 0)
				return -1;
			from = i;
		}
	if (first == 0)
		return -1;
	if (from < 0)
		return line[first - 1].kind == RETURN || (line[first - 1].kind == BRANCH
		    && !line[first - 1].conditional) ? -1 : first;
	return from == first - 1 && !line[from].conditional && !line[from].table ? from : -1;
}

/* The loop does not change what the line uses. */
static bool unchanged(const struct line *l, int first, int last)
{
	int i, k;

	for (k = 1; k < l->nregs; k++) {
		if (l->reg[k] == SP)
			return false;
		for (i = first; i <= last; i++)
			if (&line[i] != l && (line[i].defs & BIT(l->reg[k])))
				return false;
		if (l->reg[k] == l->reg[0])
			return false;
	}
	/* a copy is no work */
	return !is(l, "MOV", 2) || strlen(l->text) != 7;
}

/* Line i adds what changes in the loop, and a load or store adds what does
 * not: exchange them, so that hoist() can move the sum. */
static bool constant_first(int i, int first, int last)
{
	int k, use, changing, fixed;
	const char *sum, *address;
	char s[2 * MAXTEXT], a[MAXTEXT];
	struct line *l = &line[i], *m;
	unsigned defs = 0;

	if (!is(l, "ADD", 3) || l->conditional
	    || strncmp(l->text, "ADD \1,\2,\3", 9) != 0)
		return false;
	sum = l->text + 9;
	if (*sum != '\0' && strncmp(sum, ",LSL#", 5) != 0)
		return false;
	use = last_use(i, l->reg[0]);
	if (use <= i || use > last || modified(i, use, l->reg[0]))
		return false;
	m = &line[use];
	if ((m->kind != LOAD && m->kind != STORE) || m->nregs != 3 || m->conditional
	    || (strncmp(m->text + 3, " \1,[\2,\3", 7) != 0
		&& strncmp(m->text + 3, ".B \1,[\2,\3", 9) != 0))
		return false;
	address = strchr(m->text, '\3') + 1;
	if (strcmp(address, "]") != 0 && strncmp(address, ",LSL#", 5) != 0)
		return false;
	changing = l->reg[2];
	fixed = m->reg[2];
	if (m->reg[1] != l->reg[0] || (m->kind == STORE && m->reg[0] == l->reg[0])
	    || fixed == l->reg[0] || changing == l->reg[0] || changing == fixed)
		return false;
	for (k = i + 1; k < use; k++)
		if ((line[k].uses & BIT(l->reg[0])) || (line[k].defs & BIT(changing)))
			return false;
	for (k = first; k <= last; k++)
		defs |= line[k].defs;
	if (!(defs & BIT(changing)) || (defs & (BIT(fixed) | BIT(l->reg[1])))
	    || l->reg[1] == SP || fixed == SP)
		return false;

	sprintf(a, "%.*s", (int) strlen(address) - 1, address);
	sprintf(s, "%.*s R%d,[R%d,R%d%s]", (int) strcspn(m->text, " "), m->text,
	    m->reg[0], l->reg[0], changing, sum);
	set(m, s);
	sprintf(s, "ADD R%d,R%d,R%d%s", l->reg[0], l->reg[1], fixed, a);
	set(l, s);
	return true;
}

static void hoist(int first, int last, unsigned saved)
{
	int at = entry(first, last), i, k, r, use;
	unsigned busy, available, changed;
	char s[2 * MAXTEXT];

	if (at < 0)
		return;
	busy = line[at].kind == BRANCH ? line[at].live : 0;
	for (i = first; i <= last; i++) {
		if (line[i].kind == CALL || line[i].kind == PUSH || line[i].kind == POP
		    || line[i].kind == RETURN)
			return;
		busy |= line[i].defs | line[i].uses | line[i].live;
	}
	available = (SCRATCH | BIT(LR) | saved) & ~busy;

	for (i = first; i <= last; i++)
		if (constant_first(i, first, last))
			analyze();
	for (i = first; i <= last; i++) {
		struct line *l = &line[i];

		if (l->kind != ALU || !computes(l) || (l->uses & FLAGS)
		    || !unchanged(l, first, last))
			continue;
		r = l->reg[0];
		use = last_use(i, r);
		if (use <= i) {
			/* the only value of this register in the loop, as after an
			 * inner loop was changed */
			for (k = first; k <= last; k++)
				if (k != i && (line[k].defs & BIT(r)))
					break;
			if (k > last && !((line[at].kind == BRANCH ? line[at].live
			    : line[first].live) & BIT(r))) {
				print(l, s);
				erase(i);
				insert(at, s);
				at++;
				first++;
				analyze();
			}
			continue;
		}
		if (modified(i, use, r))
			continue;
		/* it can be there already, if nothing has overwritten it */
		changed = 0;
		for (k = at - 1; k >= 0 && k >= at - 6 && !ends_block(&line[k]); k--) {
			if (line[k].kind == ALU && same_value(&line[k], l)
			    && (available & BIT(line[k].reg[0] + 16))
			    && !(changed & BIT(line[k].reg[0])))
				break;
			changed |= line[k].defs;
		}
		if (k < 0 || k < at - 6 || ends_block(&line[k])) {
			static const int order[] = { 8, 3, 2, 1, 0, 14, 4, 5, 6, 7, 9, 10 };
			unsigned n;

			for (n = 0; n < sizeof order / sizeof *order; n++)
				if (available & BIT(order[n]))
					break;
			if (n == sizeof order / sizeof *order)
				continue;
			k = order[n];
			save(i, use);
			if (!rename_value(i, use, r, k)) {
				restore(i, use);
				continue;
			}
			print(&line[i], s);
			available = (available & ~BIT(k)) | BIT(k + 16);
			erase(i);
			insert(at, s);
			at++;
			first++;
		} else {
			k = line[k].reg[0];
			save(i, use);
			if (!rename_value(i, use, r, k)) {
				restore(i, use);
				continue;
			}
			erase(i);
			last--;
			i--;
		}
		analyze();
	}
}

static void loops(unsigned saved)
{
	int i, span;

	/* the inner loops first */
	for (span = 1; span < nlines; span *= 2)
		for (i = 0; i < nlines; i++)
			if (line[i].kind == BRANCH && line[i].to < i
			    && i - line[i].to >= span && i - line[i].to < 2 * span)
				hoist(line[i].to, i, saved);
}

/* A few lines without calls: worth two more instructions */
static bool short_loop(int first, int last)
{
	int i;

	if (last - first > 30)
		return false;
	for (i = first; i <= last; i++)
		if (line[i].kind == CALL || line[i].kind == RETURN)
			return false;
	return true;
}

/* L: compare : Bcc out : ... : BAL L : out:	The test goes to the end. */
static void rotate(void)
{
	int i;

	for (i = 0; i + 1 < nlines; i++) {
		int top, c;
		char s[2 * MAXTEXT], name[MAXTEXT];

		bool near;

		if (line[i].kind != BRANCH || line[i].conditional || line[i].table
		    || line[i].to >= i)
			continue;
		top = line[i].to;
		near = line[top + 2].to == i + 1;
		if (top + 2 >= i || line[top + 2].kind != BRANCH || !line[top + 2].conditional
		    || (!near && !short_loop(top, i)) || !(line[top + 1].defs & FLAGS)
		    || line[top + 1].conditional || ends_block(&line[top + 1])
		    || strlen(line[top].target) > 30)
			continue;
		memcpy(name, line[top + 2].text + 1, 2);
		name[2] = '\0';
		c = find(name, conditions);
		if (c < 0)
			continue;
		sprintf(name, "%.30st", line[top].target);
		print(&line[top + 1], s);
		set(&line[i], s);
		sprintf(s, "B%s %s", inverse[c], name);
		insert(i + 1, s);
		if (!near) {
			sprintf(s, "BAL %s", line[top + 2].target);
			insert(i + 2, s);
		}
		sprintf(s, "%s:", name);
		insert(top + 3, s);
		analyze();
	}
}

/* A branch over a few instructions, or a choice between two of them: make them
 * conditional. */
static bool can_be_conditional(const struct line *l)
{
	const char *space = strchr(l->text, ' ');
	const char *dot = strchr(l->text, '.');
	long long n;

	if ((l->kind != ALU && l->kind != LOAD && l->kind != STORE) || l->conditional
	    || ((l->defs | l->uses) & (FLAGS | BIT(SP))) || (dot != 0 && dot < space))
		return false;
	if (l->kind == ALU)
		return strncmp(l->text, "ADR ", 4) != 0 && strstr(l->text, "MULL ") == 0
		    && (!number(l, &n) || (n >= 0 && n <= 255));
	return strchr(l->text, '[') != 0 && strstr(l->text, "],") == 0;
}

static void make_conditional(struct line *l, const char *condition)
{
	char s[2 * MAXTEXT], new[2 * MAXTEXT], *p;

	print(l, s);
	p = strchr(s, ' ');
	*p = '\0';
	sprintf(new, "%s.%s %s", s, condition, p + 1);
	set(l, new);
}

static int references(int to)
{
	int i, n = 0;

	for (i = 0; i < nlines; i++)
		if (line[i].kind == BRANCH && line[i].to == to)
			n++;
	return n;
}

static void conditional(void)
{
	int i, k, a, b, c;
	char name[3];

	for (i = 0; i + 2 < nlines; i++) {
		if (line[i].kind != BRANCH || !line[i].conditional || line[i].table
		    || line[i].to <= i)
			continue;
		memcpy(name, line[i].text + 1, 2);
		name[2] = '\0';
		c = find(name, conditions);
		if (c < 0)
			continue;
		for (a = i + 1; a < nlines && a <= i + 3 && can_be_conditional(&line[a]); a++)
			;
		if (a == i + 1 || a >= nlines)
			continue;
		if (line[i].to == a) {
			for (k = i + 1; k < a; k++)
				make_conditional(&line[k], inverse[c]);
			erase(i);
			analyze();
			continue;
		}
		if (a > i + 3 || line[a].kind != BRANCH || line[a].conditional
		    || line[i].to != a + 1 || references(a + 1) != 1)
			continue;
		for (b = a + 2; b < nlines && b <= a + 3 && can_be_conditional(&line[b]); b++)
			;
		if (b == a + 2 || b >= nlines || line[a].to != b)
			continue;
		for (k = i + 1; k < a; k++)
			make_conditional(&line[k], inverse[c]);
		for (k = a + 2; k < b; k++)
			make_conditional(&line[k], conditions[c]);
		erase(a + 1);
		erase(a);
		erase(i);
		analyze();
	}
}

/* Where branches meet, MOV Rd,Rs: compute the value in Rd in each of them. */
static int source(int end, int d, int s)
{
	int k;

	for (k = end; k >= 0 && !ends_block(&line[k]); k--) {
		if (line[k].defs & BIT(s))
			return computes(&line[k])
			    && (line[k].defs & BIT(d)) == 0 ? k : -1;
		if (((line[k].defs | line[k].uses) & BIT(d)) || line[k].kind == PUSH
		    || line[k].kind == POP)
			return -1;
	}
	return -1;
}

static void joins(void)
{
	int i, k, d, s, e, pass, n;

	for (i = 1; i + 1 < nlines; i++) {
		if (line[i].kind != LABEL || !is(&line[i + 1], "MOV", 2)
		    || strlen(line[i + 1].text) != 7)
			continue;
		d = line[i + 1].reg[0];
		s = line[i + 1].reg[1];
		if (d >= SP || s >= SP || d == s || (line[i + 1].live & BIT(s)))
			continue;
		for (pass = n = 0; pass < 2; pass++) {
			bool good = true;

			for (k = 0; k < nlines && good; k++) {
				if (k == i)
					e = i - 1;
				else if (line[k].kind == BRANCH && line[k].to == i) {
					if (line[k].conditional)
						good = false;
					e = k - 1;
				} else
					continue;
				if (k == i && (line[e].kind == RETURN
				    || (line[e].kind == BRANCH && !line[e].conditional)))
					continue;
				e = good ? source(e, d, s) : -1;
				if (e < 0)
					good = false;
				else if (pass == 1) {
					int last = k - 1;

					good = rename_value(e, last, s, d);
				} else {
					/* would it be legal? */
					save(e, k - 1);
					good = rename_value(e, k - 1, s, d);
					restore(e, k - 1);
					n++;
				}
			}
			if (!good)
				break;
		}
		if (pass == 2 && n > 0) {
			erase(i + 1);
			analyze();
		}
	}
}

/* Division by a constant: Hacker's Delight, chapter 10. An unsigned divisor is
 * less than 2^31. */

static bool magic_unsigned(unsigned long long d, unsigned long long *m, int *shift)
{
	/* the smallest p for which 2^p / d, rounded up, is good enough */
	unsigned long long two = 1ull << 32, q;
	int p;

	for (p = 0;; p++) {
		q = ((two << p) + d - 1) / d;		/* p + 32 bits */
		if (q * d - (two << p) <= (1ull << p))
			break;
	}
	*m = (unsigned long long) (q & 0xFFFFFFFFull);
	*shift = p;
	return q >= two;		/* the multiplier has 33 bits */
}

static long long magic_signed(long long d, int *shift)
{
	unsigned long long two31 = 1ull << 31, ad = d < 0 ? -(long long) d : d;
	unsigned long long t = two31 + (d < 0), anc = t - 1 - t % ad;
	int p = 31;
	unsigned long long delta, q1, r1, q2, r2;
	long long m;

	q1 = two31 / anc;
	r1 = two31 - q1 * anc;
	q2 = two31 / ad;
	r2 = two31 - q2 * ad;
	do {
		p++;
		q1 *= 2;
		r1 *= 2;
		if (r1 >= anc) {
			q1++;
			r1 -= anc;
		}
		q2 *= 2;
		r2 *= 2;
		if (r2 >= ad) {
			q2++;
			r2 -= ad;
		}
		delta = ad - r2;
	} while (q1 < delta || (q1 == delta && r1 == 0));
	m = (long long) (q2 + 1);
	if (m >= (long long) two31)
		m -= 1ll << 32;
	*shift = p - 32;
	return (long long) (d < 0 ? -m : m);
}

/* A load from a name */
static bool symbol(const struct line *l, char *name, long long *offset)
{
	return l->kind == LOAD && named(l, name, offset);
}

/* Constants of eight bytes in .rom that only this file knows */
static struct constant {
	char name[16];
	unsigned word[2];
} *constant;
static int nconstants, constantsize;

/* Look at each line of the file: a label, and then its eight bytes. */
static void find_constant(const char *s)
{
	static bool rom;
	static char name[16];
	unsigned long long v = 0;
	size_t n = strcspn(s, "\n");
	char *end;
	int i;

	if (strncmp(s, ".sect ", 6) == 0)
		rom = strcmp(s, ".sect .rom\n") == 0;
	if (*name != '\0' && strncmp(s, ".data8\t", 7) == 0) {
		v = strtoull(s + 7, &end, 0);
		if (end == s + 7 || *end != '\n')
			*name = '\0';
	} else if (*name != '\0' && strncmp(s, ".data1\t", 7) == 0) {
		end = (char *) s + 6;
		for (i = 0; i < 8 && *end == (i ? ',' : '\t'); i++)
			v |= (unsigned long long) (strtoul(end + 1, &end, 0) & 0xFF) << 8 * i;
		if (i < 8 || *end != '\n')
			*name = '\0';
	} else
		*name = '\0';
	if (*name != '\0') {
		if (nconstants == constantsize) {
			constantsize = constantsize ? 2 * constantsize : 64;
			constant = realloc(constant, constantsize * sizeof *constant);
			if (constant == 0) {
				fprintf(stderr, "out of memory\n");
				exit(1);
			}
		}
		strcpy(constant[nconstants].name, name);
		constant[nconstants].word[0] = v & 0xFFFFFFFFul;
		constant[nconstants++].word[1] = v >> 32;
	}
	*name = '\0';
	if (rom && strncmp(s, "__II", 4) == 0 && s[n - 1] == ':' && n < sizeof name) {
		memcpy(name, s, n - 1);
		name[n - 1] = '\0';
	}
}

/* Bytes of MOV Rd,#n with its literal */
static int size_of(unsigned long n)
{
	int i;
	unsigned long m = ~n & 0xFFFFFFFFul;

	for (i = 0; i < 16; i++) {
		if (n <= 255 || m <= 255)
			return 4;
		n = (n << 2 | n >> 30) & 0xFFFFFFFFul;
		m = (m << 2 | m >> 30) & 0xFFFFFFFFul;
	}
	return 8;
}

static void constant_loads(void)
{
	char name[MAXTEXT], s[2 * MAXTEXT];
	long long offset;
	int i, k;

	for (i = 0; i < nlines; i++) {
		if (!symbol(&line[i], name, &offset) || (offset != 0 && offset != 4))
			continue;
		for (k = nconstants - 1; k >= 0; k--)
			if (strcmp(constant[k].name, name) == 0)
				break;
		/* ADR, LDMIA and the literal of ADR are 12 bytes. */
		if (k < 0 || size_of(constant[k].word[0]) + size_of(constant[k].word[1]) > 12)
			continue;
		sprintf(s, "MOV R%d,#%ld", line[i].reg[0],
		    (long) (constant[k].word[offset / 4] ^ 0x80000000ul) - 0x7FFFFFFFL - 1);
		set(&line[i], s);
	}
	analyze();
}

static int put(int at, const char *s)
{
	insert(at, s);
	return at + 1;
}

/* The value of MOV or MVN R,#n, as 32 bits with a sign */
static bool loads_number(const struct line *l, long long *n)
{
	bool not = is(l, "MVN", 1);

	if ((!not && !is(l, "MOV", 1)) || !number(l, n))
		return false;
	if (not)
		*n = ~*n;
	if (*n > 0x7FFFFFFFL)
		*n -= 0x7FFFFFFFL + 1L + 0x7FFFFFFFL + 1L;
	return true;
}

/* n = (2 ** step + 1) * 2 ** scale, or with -step: (2 ** -step - 1) * 2 ** scale,
 * or with step 0: 2 ** scale */
static bool times(long long n, int *step, int *scale)
{
	int k;

	if (n <= 0)
		return false;
	for (*scale = 0; (n & 1) == 0; n >>= 1)
		++*scale;
	*step = 0;
	if (n == 1)
		return true;
	for (k = 1; k < 31; k++) {
		if (n == (1LL << k) + 1) {
			*step = k;
			return true;
		}
		if (n == (1LL << k) - 1) {
			*step = -k;
			return true;
		}
	}
	return false;
}

/* Is a signed number a multiple of 2 ** k? The low bits tell it.
 * MOV Ra,Rx,ASR#31 : ADD Rb,Rx,Ra,LSR#32-k : MOV Rc,Rb,ASR#k :
 * SUB Rd,Rx,Rc,LSL#k : CMP Rd,#0 : BEQ or BNE */
static void multiples(void)
{
	char s[2 * MAXTEXT];
	long long n;
	int i, k, x;

	for (i = 0; i + 5 < nlines; i++) {
		struct line *l = &line[i];

		if (!is(l, "MOV", 2) || strcmp(l->text + 7, ",ASR#31") != 0
		    || !is(l + 1, "ADD", 3) || !is(l + 2, "MOV", 2) || !is(l + 3, "SUB", 3)
		    || !is(l + 4, "CMP", 1) || !number(l + 4, &n) || n != 0
		    || l[5].kind != BRANCH || (strncmp(l[5].text, "BEQ ", 4) != 0
			&& strncmp(l[5].text, "BNE ", 4) != 0))
			continue;
		x = l->reg[1];
		if (sscanf(l[2].text + 7, ",ASR#%d", &k) != 1 || k < 1 || k > 8)
			continue;
		sprintf(s, ",LSR#%d", 32 - k);
		if (strcmp(l[1].text + 9, s) != 0)
			continue;
		sprintf(s, ",ASR#%d", k);
		if (strcmp(l[2].text + 7, s) != 0)
			continue;
		sprintf(s, ",LSL#%d", k);
		if (strcmp(l[3].text + 9, s) != 0)
			continue;
		if (l->reg[0] == x || l[1].reg[1] != x || l[1].reg[2] != l->reg[0]
		    || l[2].reg[1] != l[1].reg[0] || l[1].reg[0] == x || l[2].reg[0] == x
		    || l[3].reg[1] != x || l[3].reg[2] != l[2].reg[0]
		    || l[4].reg[0] != l[3].reg[0]
		    || (l[5].live & (FLAGS | BIT(l->reg[0]) | BIT(l[1].reg[0])
			| BIT(l[2].reg[0]) | (l[3].reg[0] == x ? 0 : BIT(l[3].reg[0])))))
			continue;
		if (l[3].reg[0] == x && (l[5].live & BIT(x)))
			continue;
		sprintf(s, "TST R%d,#%d", x, (1 << k) - 1);
		set(l + 4, s);
		for (k = 3; k >= 0; k--)
			erase(i + k);
		analyze();
	}
}

static void list(char *s, unsigned regs)
{
	int r;

	for (r = 0; r < 16; r++)
		if (regs & BIT(r))
			s += sprintf(s, "%sR%d", s[-1] == '{' ? "" : ",", r);
	strcpy(s, "}");
}

/* A register for the quotient of line q until the lines at .. end, which
 * divide the same number again: its own, or a free one, or -1 */
static int kept_quotient(int q, int at, int end, int x, int reg)
{
	static const int others[] = { 1, 11, 2, 0, 8, -1 };
	unsigned defs = 0, all = line[q].live;
	int k;

	for (k = q + 1; k < at; k++) {
		if (ends_block(&line[k]))
			return -1;
		defs |= line[k].defs;
		all |= line[k].defs | line[k].uses | line[k].live;
	}
	if (defs & BIT(x))
		return -1;
	/* the call at the end goes away */
	for (; k < end; k++) {
		defs |= line[k].defs;
		all |= line[k].defs | line[k].uses;
	}
	if (!(defs & BIT(reg)))
		return reg;
	for (k = 0; others[k] >= 0; k++)
		if (others[k] != x && !(all & BIT(others[k])))
			return others[k];
	return -1;
}


static void divisions(void)
{
	enum { MAXKNOWN = 8 };
	struct { int at, x, reg; long long d; bool is_signed; } known[MAXKNOWN];
	int nknown = 0;
	int i, at, x, hi, lo, tmp, shift, step, scale;
	unsigned live;
	long long d, m;
	bool is_signed, add;
	char s[2 * MAXTEXT];

	for (i = 2; i < nlines; i++) {
		struct line *push;
		unsigned rest;
		int first, k, r, q;

		if (line[i].kind != CALL || (strcmp(line[i].target, ".dvu") != 0
		    && strcmp(line[i].target, ".dvi") != 0) || line[i - 1].kind != PUSH)
			continue;
		is_signed = line[i].target[3] == 'i';
		if (!loads_number(&line[i - 2], &d))
			continue;
		if (line[i - 1].reg[1] != line[i - 2].reg[0])
			continue;
		if (line[i - 1].nregs > 2) {
			at = i - 2;
			push = &line[i - 1];
			first = 2;
		} else if (i > 2 && line[i - 3].kind == PUSH) {
			at = i - 3;
			push = &line[i - 3];
			first = 1;
		} else
			continue;
		x = push->reg[first];
		/* the others in the list stay on the stack */
		rest = 0;
		for (k = 1; k < push->nregs; k++) {
			if (k > 1 && push->reg[k] <= push->reg[k - 1])
				break;
			if (k > first)
				rest |= BIT(push->reg[k]);
		}
		if (k < push->nregs)
			continue;
		if (x >= SP || (is_signed ? d > -2 && d < 2 : d < 2)
		    || d == -0x7FFFFFFFL - 1)
			continue;
		live = line[i].live;
		/* the register of the divisor can be used after this */
		if (live & BIT(line[i - 2].reg[0]) & ~(BIT(2) | BIT(3)))
			continue;
		/* the same division before, with a quotient that is still there */
		r = -1;
		for (q = nknown - 1; q >= 0; q--)
			if (known[q].x == x && known[q].d == d && known[q].is_signed == is_signed)
				break;
		if (q >= 0 && (r = kept_quotient(known[q].at, at, i, x, known[q].reg)) >= 0
		    && r != known[q].reg) {
			sprintf(s, "MOV R%d,R%d", r, known[q].reg);
			insert(known[q].at + 1, s);
			for (k = 0; k < nknown; k++)
				if (known[k].at > known[q].at)
					known[k].at++;
			i++;
			at++;
		}
		while (i >= at)
			erase(i--);
		if (rest != 0) {
			strcpy(s, "STMFD R12<,{");
			list(s + strlen(s), rest);
			at = put(at, s);
		}

		/* the call changed R0-R3 and R11 */
		hi = x == 3 ? 1 : 3;
		lo = x == 0 ? 11 : 0;
		tmp = x == 2 ? (hi == 1 ? 11 : 1) : 2;
		if (r >= 0) {
			if (r != hi) {
				sprintf(s, "MOV R%d,R%d", hi, r);
				at = put(at, s);
			}
		} else if (is_signed) {
			m = magic_signed(d, &shift);
			sprintf(s, "MOV R%d,#%lld", lo, m);
			at = put(at, s);
			sprintf(s, "SMULL R%d,R%d,R%d,R%d", lo, hi, lo, x);
			at = put(at, s);
			if (d > 0 && m < 0) {
				sprintf(s, "ADD R%d,R%d,R%d", hi, hi, x);
				at = put(at, s);
			} else if (d < 0 && m > 0) {
				sprintf(s, "SUB R%d,R%d,R%d", hi, hi, x);
				at = put(at, s);
			}
			if (shift > 0) {
				sprintf(s, "MOV R%d,R%d,ASR#%d", hi, hi, shift);
				at = put(at, s);
			}
			sprintf(s, "ADD R%d,R%d,R%d,LSR#31", hi, hi, hi);
			at = put(at, s);
		} else {
			unsigned long long u;

			add = magic_unsigned((unsigned long long) d & 0xFFFFFFFFull, &u, &shift);
			m = u > 0x7FFFFFFFull ? -(long long) (0xFFFFFFFFull - u) - 1 : (long long) u;
			sprintf(s, "MOV R%d,#%lld", lo, m);
			at = put(at, s);
			sprintf(s, "UMULL R%d,R%d,R%d,R%d", lo, hi, lo, x);
			at = put(at, s);
			if (add) {
				sprintf(s, "SUB R%d,R%d,R%d", lo, x, hi);
				at = put(at, s);
				sprintf(s, "ADD R%d,R%d,R%d,LSR#1", hi, hi, lo);
				at = put(at, s);
				shift--;
			}
			if (shift > 0) {
				sprintf(s, "MOV R%d,R%d,LSR#%d", hi, hi, shift);
				at = put(at, s);
			}
		}
		if (r < 0) {
			if (nknown == MAXKNOWN)
				memmove(known, known + 1, --nknown * sizeof *known);
			known[nknown].at = at - 1;
			known[nknown].x = x;
			known[nknown].d = d;
			known[nknown].is_signed = is_signed;
			known[nknown++].reg = hi;
		}
		if ((live & BIT(2)) && times(d, &step, &scale)) {
			/* the divisor is (2 ** step +- 1) * 2 ** scale */
			int from = hi;

			if (step != 0) {
				sprintf(s, "%s R%d,R%d,R%d,LSL#%d", step > 0 ? "ADD" : "RSB",
				    tmp, hi, hi, step > 0 ? step : -step);
				at = put(at, s);
				from = tmp;
			}
			sprintf(s, scale > 0 ? "SUB R2,R%d,R%d,LSL#%d" : "SUB R2,R%d,R%d",
			    x, from, scale);
			at = put(at, s);
		} else if (live & BIT(2)) {
			sprintf(s, "MOV R%d,#%lld", lo, d);
			at = put(at, s);
			sprintf(s, "MUL R%d,R%d,R%d", tmp, lo, hi);
			at = put(at, s);
			sprintf(s, "SUB R2,R%d,R%d", x, tmp);
			at = put(at, s);
		}
		if (hi != 3 && (live & BIT(3))) {
			sprintf(s, "MOV R3,R%d", hi);
			at = put(at, s);
		}
		analyze();
		i = at;
	}
}

/* Only the low bits of a register are stored: do not clear the others. */
static void narrow_stores(void)
{
	int i, k, t, x, bits;
	char zero[16], left[16], right[2][16];
	bool pair;

	for (i = 1; i < nlines; i++) {
		if (line[i].kind != STORE || line[i].conditional)
			continue;
		if (strncmp(line[i].text, "STR.B ", 6) == 0)
			bits = 24;
		else if (strncmp(line[i].text, "STRH ", 5) == 0)
			bits = 16;
		else
			continue;
		t = line[i].reg[0];
		for (k = 1; k < line[i].nregs; k++)
			if (line[i].reg[k] == t)
				break;
		if (k < line[i].nregs)
			continue;
		for (k = i - 1; k >= 0 && !ends_block(&line[k])
		    && !((line[k].defs | line[k].uses) & BIT(t)); k--)
			;
		if (k < 0 || !is(&line[k], bits == 24 && strncmp(line[k].text, "AND", 3) == 0
		    ? "AND" : "MOV", 2) || line[k].reg[0] != t || last_use(k, t) != i)
			continue;
		sprintf(zero, ",#255");
		sprintf(left, ",LSL#%d", bits);
		sprintf(right[0], ",ASR#%d", bits);
		sprintf(right[1], ",LSR#%d", bits);
		x = line[k].reg[1];
		pair = false;
		if (strcmp(line[k].text + 7, zero) == 0 && line[k].text[0] == 'A')
			;
		else if ((strcmp(line[k].text + 7, right[0]) == 0
			|| strcmp(line[k].text + 7, right[1]) == 0) && k > 0
		    && is(&line[k - 1], "MOV", 2) && strcmp(line[k - 1].text + 7, left) == 0
		    && line[k - 1].reg[0] == x && (x == t || !(line[k].live & BIT(x)))) {
			pair = true;
			x = line[k - 1].reg[1];
		} else
			continue;
		{
			int j;

			for (j = k + 1; j < i; j++)
				if (line[j].defs & BIT(x))
					break;
			if (x >= SP)
				continue;
			if (j < i) {
				if (pair) {
					char copy[2 * MAXTEXT];

					sprintf(copy, "MOV R%d,R%d", t, x);
					set(&line[k], copy);
					erase(k - 1);
					i--;
					analyze();
				}
				continue;
			}
		}
		line[i].reg[0] = x;
		masks(&line[i]);
		erase(k);
		i--;
		if (pair) {
			erase(k - 1);
			i--;
		}
		analyze();
	}
}

/* The first test of a loop that counts: MOV R,#n : CMP R,#m : Bcc */
/* Does the branch go, after a comparison of n with m? */
static bool outcome(const struct line *b, long long n, long long m, bool *taken)
{
	static const char *const list[] = { "BGE", "BGT", "BLE", "BLT", "BEQ", "BNE", 0 };
	char name[4];

	memcpy(name, b->text, 3);
	name[3] = '\0';
	switch (b->text[3] == ' ' ? find(name, list) : -1) {
	case 0: *taken = n >= m; break;
	case 1: *taken = n > m; break;
	case 2: *taken = n <= m; break;
	case 3: *taken = n < m; break;
	case 4: *taken = n == m; break;
	case 5: *taken = n != m; break;
	default: return false;
	}
	return true;
}

static void unused_labels(void);

static void known_tests(void)
{
	int i;
	long long n, m;
	bool taken;
	char s[2 * MAXTEXT];

	for (i = 0; i + 2 < nlines; i++) {
		struct line *b = &line[i + 2];

		if (!loads_number(&line[i], &n) || !is(&line[i + 1], "CMP", 1)
		    || line[i + 1].reg[0] != line[i].reg[0] || !number(&line[i + 1], &m)
		    || b->kind != BRANCH || !b->conditional || (b->live & FLAGS))
			continue;
		if (!outcome(b, n, m, &taken))
			continue;
		if (taken) {
			sprintf(s, "BAL %s", b->target);
			set(b, s);
		} else
			erase(i + 2);
		erase(i + 1);
		analyze();
	}
}

/* Labels that no branch uses would only hide what is next to each other. */
/* Remove what cannot be reached, branches to a branch, and branches to the
 * next line. */
static void straighten(void)
{
	int i, k, n;
	bool changed;

	do {
		changed = false;
		for (i = 0; i < nlines; i++) {
			struct line *l = &line[i];

			if (l->kind == RETURN || (l->kind == BRANCH && !l->conditional))
				while (i + 1 < nlines && line[i + 1].kind != LABEL) {
					erase(i + 1);
					changed = true;
				}
		}
		if (!analyze())
			return;
		for (i = 0; i < nlines; i++) {
			struct line *l = &line[i];

			if (l->kind != BRANCH || l->table)
				continue;
			k = l->to;
			for (n = 0; n < 8; n++) {
				while (k + 1 < nlines && line[k].kind == LABEL)
					k++;
				if (line[k].kind != BRANCH || line[k].conditional || line[k].table
				    || line[k].to == l->to)
					break;
				k = line[k].to;
				strcpy(strchr(l->text, ' ') + 1, line[k].target);
				strcpy(l->target, line[k].target);
				changed = true;
			}
			for (k = i + 1; k < nlines && line[k].kind == LABEL; k++)
				if (strcmp(line[k].target, l->target) == 0)
					break;
			if (k < nlines && line[k].kind == LABEL) {
				erase(i--);
				changed = true;
			}
			if (changed && !analyze())
				return;
		}
	} while (changed);
	unused_labels();
}

/* The line in the same block that puts a number in register r, which is still
 * there before line at; or -1. */
static int number_from(int at, int r, long long *n)
{
	int i;

	for (i = at - 1; i >= 0 && !ends_block(&line[i]); i--)
		if (line[i].defs & BIT(r))
			return !line[i].conditional && loads_number(&line[i], n) ? i : -1;
	return -1;
}

/* The same if the number is needed after the test, as in a loop that counts */
static bool known_entry(int i, int r, long long m)
{
	int k;
	long long n;
	bool taken, any = false;
	char s[2 * MAXTEXT];

	for (k = 1; k < nlines; k++) {
		if (line[k].kind != BRANCH || line[k].conditional || line[k].table
		    || line[k].to != i || number_from(k, r, &n) < 0
		    || !outcome(&line[i + 2], n, m, &taken) || !taken)
			continue;
		sprintf(s, "BAL %s", line[i + 2].target);
		set(&line[k], s);
		analyze();
		any = true;
	}
	return any;
}

/* A label with a comparison and a branch: if a number is known where the
 * code comes from, it can go straight to the end of the branch. */
static void known_branches(void)
{
	static int names;
	int i, k;
	long long n, m;
	bool taken, any = false;
	char s[2 * MAXTEXT], next[16];

	for (i = 1; i + 3 < nlines; i++) {
		int r;

		if (line[i].kind != LABEL || !is(&line[i + 1], "CMP", 1)
		    || !number(&line[i + 1], &m) || line[i + 2].kind != BRANCH
		    || !line[i + 2].conditional || line[i + 2].table
		    || !outcome(&line[i + 2], 0, 0, &taken))
			continue;
		r = line[i + 1].reg[0];
		if (line[i + 2].live & FLAGS)
			continue;
		if (line[i + 2].live & BIT(r)) {
			if (known_entry(i, r, m))
				any = true;
			continue;
		}
		*next = '\0';
		for (k = 1; k < nlines; k++) {
			bool falls = k == i;

			if (!falls && (line[k].kind != BRANCH || line[k].conditional
			    || line[k].table || line[k].to != i))
				continue;
			if (!loads_number(&line[k - 1], &n) || line[k - 1].reg[0] != r
			    || line[k - 1].conditional)
				continue;
			outcome(&line[i + 2], n, m, &taken);
			if (!taken && *next == '\0') {
				sprintf(next, "Ir%d", ++names);
				sprintf(s, "%s:", next);
				insert(i + 3, s);
				if (k > i)
					k++;
			}
			sprintf(s, "BAL %s", taken ? line[i + 2].target : next);
			if (falls) {
				set(&line[k - 1], s);	/* the label is next */
			} else {
				set(&line[k], s);
				erase(k - 1);
				if (k <= i)
					i--;
				k--;
			}
			any = true;
			analyze();
		}
	}
	if (any)
		straighten();
}

/* A small number that one instruction uses becomes a part of it. */
static void small_numbers(void)
{
	static const char *const ops[] = {
		"ADD", "SUB", "RSB", "AND", "ORR", "EOR", "ADC", "SBC", "RSC", "BIC", 0
	};
	static const char *const swapped[] = {
		"ADD", "RSB", "SUB", "AND", "ORR", "EOR", "ADC", "RSC", "SBC", 0
	};
	char s[2 * MAXTEXT], op[4];
	int i, k, t, use, o;
	long long n;

	for (i = 0; i < nlines; i++) {
		struct line *u;
		bool flags;

		if (!loads_number(&line[i], &n) || line[i].conditional || n < 0 || n > 255
		    || (line[i].defs & FLAGS))
			continue;
		t = line[i].reg[0];
		use = last_use(i, t);
		if (use <= i || modified(i, use, t))
			continue;
		for (k = i + 1; k < use; k++)
			if (line[k].uses & BIT(t))
				break;
		u = &line[use];
		if (k < use || u->conditional)
			continue;
		if (is(u, "CMP", 2) && strlen(u->text) == 7) {
			if (u->reg[1] != t || u->reg[0] == t)
				continue;
			sprintf(s, "CMP R%d,#%lld", u->reg[0], n);
		} else {
			memcpy(op, u->text, 3);
			op[3] = '\0';
			o = find(op, ops);
			flags = u->text[3] == '.';
			if (o < 0 || u->kind != ALU
			    || strcmp(u->text + 3, flags ? ".S \1,\2,\3" : " \1,\2,\3") != 0
			    || u->reg[1] == u->reg[2]
			    /* the assembler leaves out ADD R1,R1,#0 */
			    || (n == 0 && o < 3))
				continue;
			if (u->reg[2] == t)
				k = u->reg[1];
			else if (swapped[o] == 0)
				continue;
			else {
				strcpy(op, swapped[o]);
				k = u->reg[2];
			}
			sprintf(s, "%s%s R%d,R%d,#%lld", op, flags ? ".S" : "", u->reg[0], k, n);
		}
		set(u, s);
		erase(i--);
		analyze();
	}
}

/* Operations with 0, as one half of 64 bits often has them, and values that
 * nothing uses */
static void zeros(void)
{
	static const char *const same[] = { "ADD", "SUB", "ORR", "EOR", "BIC", 0 };
	char s[2 * MAXTEXT], op[4];
	long long n, offset;
	int i;

	for (i = nlines - 1; i >= 0; i--) {
		struct line *l = &line[i];
		bool frame = l->kind == LOAD && l->nregs == 2 && l->reg[1] == FP
		    && (word(l, LOAD, &offset) || part(l, &offset) != 0);

		if (l->conditional)
			continue;
		if (l->nregs > 0 && l->reg[0] < SP && (l->kind == ALU || frame)
		    && computes(l) && !(l->live & BIT(l->reg[0]))) {
			erase(i);
			analyze();
			continue;
		}
		if (l->kind != ALU || l->nregs != 2 || !number(l, &n) || n != 0
		    || l->reg[0] >= SP || l->reg[1] >= SP)
			continue;
		memcpy(op, l->text, 3);
		op[3] = '\0';
		if (is(l, op, 2) && find(op, same) >= 0)
			sprintf(s, "MOV R%d,R%d", l->reg[0], l->reg[1]);
		else if (is(l, "AND", 2))
			sprintf(s, "MOV R%d,#0", l->reg[0]);
		else if (i > 0 && strncmp(l->text, "SBC.S ", 6) == 0
		    && !(l->live & BIT(l->reg[0])) && is(&line[i - 1], "CMP", 1)
		    && number(&line[i - 1], &n) && n == 0) {
			/* no borrow from the low word */
			sprintf(s, "CMP R%d,#0", l->reg[1]);
			set(l, s);
			erase(i - 1);
			analyze();
			continue;
		} else
			continue;
		set(l, s);
		analyze();
	}
}

static void unused_labels(void)
{
	int i, k;
	bool *used = calloc(nlines + 1, sizeof *used);

	if (used == 0)
		return;
	for (i = 0; i < nlines; i++)
		if (line[i].kind == BRANCH) {
			/* of several labels, use the last */
			for (k = line[i].to; k + 1 < nlines && line[k + 1].kind == LABEL; k++)
				;
			if (line[i].table)
				k = line[i].to;
			if (k != line[i].to) {
				strcpy(strchr(line[i].text, ' ') + 1, line[k].target);
				strcpy(line[i].target, line[k].target);
				line[i].to = k;
			}
			used[k] = true;
		}
	for (i = k = 0; i < nlines; i++)
		if (line[i].kind != LABEL || used[i])
			line[k++] = line[i];
	nlines = k;
	free(used);
	analyze();
}

/* The frame */

static bool has(const struct line *l, int r)
{
	int i;

	for (i = 1; i < l->nregs; i++)
		if (l->reg[i] == r)
			return true;
	return false;
}

struct frame
{
	int body;		/* the first line after the prologue */
	unsigned saved;		/* register variables */
	long long locals;
};

/* STMFD R12<,{..,R13,R14} : ADD R13,R12,#n, or
 * STMFD R12<,{R13,R14} : MOV R13,R12 : SUB R12,R12,#n : STMFD R12<,{..} */
static bool prologue(struct frame *f)
{
	int i, k;
	long long n;

	f->saved = 0;
	f->locals = 0;
	if (nlines < 3 || line[0].kind != PUSH || !has(&line[0], FP) || !has(&line[0], LR))
		return false;
	for (k = 1; k < line[0].nregs; k++)
		if (line[0].reg[k] < SP)
			f->saved |= BIT(line[0].reg[k]);
	n = 4 * (line[0].nregs - 3);
	i = 1;
	if (line[0].nregs == 3) {
		if (!is(&line[1], "MOV", 2) || line[1].reg[0] != FP || line[1].reg[1] != SP)
			return false;
	} else {
		if (!is(&line[1], "ADD", 2) || line[1].reg[0] != FP || line[1].reg[1] != SP
		    || !number(&line[1], &f->locals) || f->locals != n)
			return false;
		f->locals = 0;
	}
	i = 2;
	if (is(&line[i], "SUB", 2) && line[i].reg[0] == SP && line[i].reg[1] == SP) {
		if (!number(&line[i], &f->locals))
			return false;
		i++;
		if (f->saved == 0 && i < nlines && line[i].kind == PUSH) {
			for (k = 1; k < line[i].nregs; k++)
				f->saved |= BIT(line[i].reg[k]);
			if (f->saved & ~SAVED)
				f->saved = 0;
			else
				i++;
		}
	}
	f->body = i;
	return (f->saved & ~SAVED) == 0;
}

/* Lines of the epilogue that ends in line i */
static int epilogue(int i, const struct frame *f)
{
	int k;
	unsigned regs = 0;

	for (k = 1; k < line[i].nregs; k++)
		regs |= BIT(line[i].reg[k]);
	if (regs == (f->saved | BIT(FP) | BIT(PC)) && f->saved != 0)
		return 1;
	if (regs != (BIT(FP) | BIT(PC)) || i < 2 || !is(&line[i - 1], "MOV", 2)
	    || line[i - 1].reg[0] != SP || line[i - 1].reg[1] != FP)
		return 0;
	if (f->saved == 0)
		return 2;
	if (line[i - 2].kind != POP)
		return 0;
	for (k = 1, regs = 0; k < line[i - 2].nregs; k++)
		regs |= BIT(line[i - 2].reg[k]);
	return regs == f->saved ? 3 : 0;
}

/* Give the function another list of registers to save. */
static void save_registers(struct frame *f, unsigned saved)
{
	int i, n, regs = 0;
	unsigned r;
	char s[2 * MAXTEXT];

	if (saved == f->saved)
		return;
	for (r = saved; r != 0; r &= r - 1)
		regs++;
	for (i = nlines - 1; i >= f->body; i--) {
		if (line[i].kind != RETURN)
			continue;
		for (n = epilogue(i, f); n > 0; n--)
			erase(i--);
		i++;
		n = i;
		if (saved != 0) {
			strcpy(s, "LDMFD R12<,{");
			list(s + strlen(s), f->locals == 0 ? saved | BIT(FP) | BIT(PC) : saved);
			n = put(n, s);
		}
		if (saved == 0 || f->locals != 0) {
			n = put(n, "MOV R12,R13");
			put(n, "LDMFD R12<,{R13,R15}");
		}
	}
	for (i = 0; i < f->body; i++)
		erase(0);
	if (f->locals == 0 && saved != 0) {
		strcpy(s, "STMFD R12<,{");
		list(s + strlen(s), saved | BIT(FP) | BIT(LR));
		i = put(0, s);
		sprintf(s, "ADD R13,R12,#%d", 4 * regs);
		i = put(i, s);
	} else {
		i = put(0, "STMFD R12<,{R13,R14}");
		i = put(i, "MOV R13,R12");
		if (f->locals != 0) {
			sprintf(s, "SUB R12,R12,#%lld", f->locals);
			i = put(i, s);
		}
		if (saved != 0) {
			strcpy(s, "STMFD R12<,{");
			list(s + strlen(s), saved);
			i = put(i, s);
		}
	}
	f->body = i;
	f->saved = saved;
	analyze();
}

/* A loop without calls */
static bool has_loop(void)
{
	int i, k;

	for (i = 0; i < nlines; i++)
		if (line[i].kind == BRANCH && line[i].to < i) {
			for (k = line[i].to; k < i && line[k].kind != CALL; k++)
				;
			if (k == i)
				return true;
		}
	return false;
}

/* The bytes that a routine takes from the stack, or -1 */
static int pops(const char *name)
{
	static const char *const none[] = {
		".adf", ".sbf", ".mlf", ".dvf", ".ngf", ".cmf", ".cff", ".cif", ".cfi",
		".cuf", ".cfu", 0
	};
	int i;

	if (strcmp(name, "_Csa") == 0 || strcmp(name, "_Csb") == 0)
		return 8;
	if (strcmp(name, "_Csa8") == 0 || strcmp(name, "_Csb8") == 0)
		return 12;
	if (*name != '.')
		return 0;	/* C: the caller takes them */
	if (strcmp(name, ".cai") == 0)
		return 4;
	if (strcmp(name, ".dvi") == 0 || strcmp(name, ".dvu") == 0)
		return 8;
	for (i = 0; none[i] != 0; i++)
		if (strncmp(name, none[i], 4) == 0)
			return 0;
	return -1;
}

/* Find for each line how many bytes are on the stack below the frame. */
static bool depths(const struct frame *f, int *depth)
{
	int i, d = 0, next;
	long long n;
	bool again, known;

	for (i = 0; i < nlines; i++)
		depth[i] = -1;
	depth[f->body] = 0;
	do {
		again = false;
		known = false;
		for (i = f->body; i < nlines; i++) {
			const struct line *l = &line[i];

			if (known) {
				if (depth[i] >= 0 && depth[i] != d)
					return false;
				depth[i] = d;
			} else if (depth[i] < 0)
				continue;
			known = true;
			d = next = depth[i];
			if (l->kind == RETURN) {
				known = false;
				continue;
			}
			/* in an epilogue */
			if ((l->kind == POP && i + 2 < nlines && line[i + 2].kind == RETURN
				&& epilogue(i + 2, f) == 3)
			    || (i + 1 < nlines && line[i + 1].kind == RETURN
				&& epilogue(i + 1, f) >= 2))
				continue;
			if (l->kind == PUSH)
				next += 4 * (l->nregs - 1);
			else if (l->kind == POP)
				next -= 4 * (l->nregs - 1);
			else if (l->kind == CALL) {
				if (pops(l->target) < 0)
					return false;
				next -= pops(l->target);
			} else if (l->defs & BIT(SP)) {
				if (!is(l, "ADD", 2) || l->reg[1] != SP || !number(l, &n)
				    || n < 0 || n % 4 != 0)
					return false;
				next -= n;
			}
			if (next < 0)
				return false;
			d = next;
			if (l->kind == BRANCH) {
				if (depth[l->to] < 0) {
					depth[l->to] = d;
					if (l->to < i)
						again = true;
				} else if (depth[l->to] != d)
					return false;
				known = l->conditional;
			}
		}
	} while (again);
	return true;
}

/* Can registers be restored from the stack pointer at each return? Without
 * saved registers, arguments of a call can still be on the stack. */
static bool balanced(const struct frame *f)
{
	int i, n, *depth = malloc((nlines + 1) * sizeof *depth);
	bool good = depth != 0 && (f->saved != 0 || depths(f, depth));

	for (i = f->body; good && i < nlines; i++)
		if (line[i].kind == RETURN) {
			n = epilogue(i, f);
			if (n == 0 || (f->saved == 0 && depth[i - n + 1] > 0))
				good = false;
		}
	free(depth);
	return good;
}

/* Can register to take the place of r? A list must stay in order. */
static bool in_order(const struct frame *f, int r, int to)
{
	int i, k, a, b;

	for (i = f->body; i < nlines; i++)
		if (line[i].kind == PUSH || line[i].kind == POP)
			for (k = 2; k < line[i].nregs; k++) {
				a = line[i].reg[k - 1];
				b = line[i].reg[k];
				if ((a == r || b == r)
				    && (a < b) != ((a == r ? to : a) < (b == r ? to : b)))
					return false;
			}
	return true;
}

/* The address of a variable or parameter: ADD or SUB Rd,R13,#n */
static bool frame_address(const struct line *l, long long *offset)
{
	/* LR can take the place of a saved register */
	if ((!is(l, "ADD", 2) && !is(l, "SUB", 2)) || l->reg[1] != FP
	    || (l->reg[0] >= SP && l->reg[0] != LR) || !number(l, offset))
		return false;
	if (l->text[0] == 'S')
		*offset = -*offset;
	return true;
}


static void small_frame(struct frame *f)
{
	static const int order[] = { 3, 2, 1, 8, 0, 14 };
	int i, k, n, r, *depth = 0;
	unsigned used = 0, keep;
	bool frame = false, negative = false, leaf = true;
	long long offset, moved, limit;
	char s[2 * MAXTEXT];

	for (i = f->body; i < nlines; i++) {
		if (line[i].kind == CALL)
			leaf = false;
		if (line[i].kind == RETURN && epilogue(i, f) == 0)
			return;
	}
	for (i = f->body; i < nlines; i++) {
		struct line *l = &line[i];

		/* the epilogue is not part of the body */
		for (n = 0; n < 3 && i + n < nlines; n++)
			if (line[i + n].kind == RETURN && epilogue(i + n, f) == n + 1)
				break;
		if (n < 3 && i + n < nlines) {
			i += n;
			continue;
		}
		for (k = 0; k < l->nregs; k++) {
			used |= BIT(l->reg[k]);
			if (l->reg[k] == SP && l->kind != PUSH && l->kind != POP
			    && (l->kind != STORE || k == 0) && (l->kind != LOAD || k == 0)
			    && !(l->defs & BIT(SP)))
				frame = true;	/* its value is used */
			if (l->reg[k] == FP) {
				char *p = strchr(l->text, '[');

				/* only [R13,#n], and its address */
				if (frame_address(l, &offset)) {
					if (offset < 0)
						negative = true;
				} else if (p == 0 || p[1] != k + 1 || strncmp(p + 2, ",#", 2) != 0
				    || (l->kind != LOAD && l->kind != STORE)
				    || p[strlen(p) - 1] != ']')
					frame = true;
				else if (atoll(p + 4) < 0)
					negative = true;
			}
		}
	}

	/* registers that need not be saved */
	keep = f->saved;
	for (r = 4; r <= 10; r++) {
		if (!(keep & BIT(r)))
			continue;
		if (used & BIT(r)) {
			if (!leaf)
				continue;
			for (n = 0; n < 6; n++)
				if (!(used & BIT(order[n])) && in_order(f, r, order[n]))
					break;
			if (n == 6)
				continue;
			for (i = f->body; i < nlines; i++) {
				for (k = 0; k < line[i].nregs; k++)
					if (line[i].reg[k] == r && line[i].kind != RETURN
					    && !(line[i].kind == POP && i + 2 < nlines
						&& line[i + 2].kind == RETURN
						&& epilogue(i + 2, f) == 3))
						line[i].reg[k] = order[n];
				masks(&line[i]);
			}
			used |= BIT(order[n]);
		}
		keep &= ~BIT(r);
	}
	analyze();
	save_registers(f, keep);
	if (frame)
		return;

	/* no frame pointer: find the parameters from the stack pointer */
	depth = malloc((nlines + 1) * sizeof *depth);
	if (depth == 0 || !depths(f, depth)) {
		free(depth);
		return;
	}
	keep = f->saved;
	if (keep != 0 || !leaf || (used & BIT(LR)))
		keep |= BIT(LR);
	moved = -8;
	for (r = 0; r < 16; r++)
		if (keep & BIT(r))
			moved += 4;
	/* The registers were below the variables. Now they are above them. */
	for (i = f->body; i < nlines; i++) {
		struct line *l = &line[i];
		char *p = strchr(l->text, '[');

		if (depth[i] >= 0 && frame_address(l, &offset)) {
			/* one instruction must be able to add it */
			offset += (offset < 0 ? 0 : moved) + (negative ? f->locals : 0) + depth[i];
			if (offset < 0 || (offset > 255 && (offset % 4 != 0 || offset > 1020))) {
				free(depth);
				return;
			}
			continue;
		}
		if (depth[i] < 0 || (l->kind != LOAD && l->kind != STORE) || p == 0
		    || !(l->uses & BIT(FP)))
			continue;
		offset = atoll(p + 4);
		limit = l->text[3] == ' ' || l->text[3] == '.' ? 4000 : 250;
		if (offset + (offset < 0 ? 0 : moved) + f->locals + depth[i] > limit) {
			free(depth);
			return;
		}
	}
	for (i = nlines - 1; i >= f->body; i--) {
		struct line *l = &line[i];
		long long drop;

		if (l->kind == RETURN) {
			int d;

			n = epilogue(i, f);
			d = depth[i - n + 1];
			while (--n > 0)
				erase(i--);
			drop = (negative ? f->locals : 0) + (d > 0 ? d : 0);
			if (keep != 0) {
				strcpy(s, "LDMFD R12<,{");
				list(s + strlen(s), (keep & ~BIT(LR)) | BIT(PC));
				set(&line[i], s);
			} else {
				memset(&line[i], 0, sizeof *line);
				line[i].kind = RETURN;
				line[i].to = -1;
				strcpy(line[i].text, "MOV R15,R14");
				masks(&line[i]);
			}
			if (drop != 0) {
				sprintf(s, "ADD R12,R12,#%lld", drop);
				insert(i, s);
			}
			continue;
		}
		if (frame_address(l, &offset)) {
			offset += (negative ? f->locals : 0) + (offset < 0 ? 0 : moved)
			    + (depth[i] > 0 ? depth[i] : 0);
			sprintf(s, offset == 0 ? "MOV R%d,R12" : "ADD R%d,R12,#%lld",
			    l->reg[0], offset);
			set(l, s);
			continue;
		}
		for (k = 0; k < l->nregs; k++)
			if (l->reg[k] == FP) {
				char *p = strchr(l->text, '[');

				offset = atoll(p + 4);
				offset += (negative ? f->locals : 0) + (offset < 0 ? 0 : moved)
				    + (depth[i] > 0 ? depth[i] : 0);
				l->reg[k] = SP;
				if (offset == 0)
					strcpy(p + 2, "]");
				else
					sprintf(p + 2, ",#%lld]", offset);
				masks(l);
			}
	}
	free(depth);
	for (i = 0; i < f->body; i++)
		erase(0);
	i = 0;
	if (keep != 0) {
		strcpy(s, "STMFD R12<,{");
		list(s + strlen(s), keep);
		i = put(i, s);
	}
	if (negative && f->locals != 0) {
		sprintf(s, "SUB R12,R12,#%lld", f->locals);
		i = put(i, s);
	}
	f->body = i;
	analyze();
}

/* ADD R12,R12,#n takes arguments of a call from the stack. Do it together with
 * the next one, or just before a push of n bytes. */
static bool drops(const struct line *l, long long *n)
{
	return is(l, "ADD", 2) && l->reg[0] == SP && l->reg[1] == SP
	    && number(l, n) && *n >= 0 && *n % 4 == 0;
}

static void drop_later(const struct frame *f)
{
	int i, k, j, *under;
	bool alone;
	long long n, m, depth;
	char s[2 * MAXTEXT];

	for (i = f->body; i < nlines; i++) {
		if (!drops(&line[i], &n))
			continue;
		/* Is there anything under what it drops? That can be an argument
		 * of the next call. */
		under = malloc((nlines + 1) * sizeof *under);
		alone = under != 0 && analyze() && depths(f, under) && under[i] == n;
		free(under);
		depth = 0;
		for (k = i + 1; k < nlines; k++) {
			struct line *l = &line[k];

			if (l->kind == LABEL || l->kind == BRANCH || l->kind == RETURN)
				break;
			if (l->kind == PUSH) {
				m = 4 * (l->nregs - 1);
				for (j = 1; j < l->nregs; j++)
					if (l->reg[j] == SP)
						break;
				if (j < l->nregs)
					break;
				if (depth == 0 && m == n) {
					print(&line[i], s);
					insert(k, s);
					erase(i);
					break;
				}
				depth += m;
			} else if (l->kind == POP) {
				depth -= 4 * (l->nregs - 1);
			} else if (l->kind == CALL) {
				if (pops(l->target) < 0 || (pops(l->target) == 0 && !alone))
					break;
				depth -= pops(l->target);
			} else if (drops(l, &m)) {
				depth -= m;
				if (depth == 0 || depth == -m) {
					if (n + m > 255)
						break;
					sprintf(s, "ADD R12,R12,#%lld", n + m);
					set(l, s);
					erase(i--);
					break;
				}
			} else if ((l->uses | l->defs) & BIT(SP)) {
				/* an argument that was pushed after the ADD */
				char *p = strchr(l->text, '[');

				if ((l->kind != LOAD && l->kind != STORE) || p == 0
				    || l->nregs != 2 || l->reg[0] == SP || strchr(p, '<') != 0)
					break;
				m = p[2] == ']' ? 0 : strncmp(p + 2, ",#", 2) == 0
				    && p[strlen(p) - 1] == ']' ? atoll(p + 4) : -1;
				if (m < 0 || m >= depth)
					break;
			}
			if (depth < 0)
				break;
		}
	}
	analyze();
}

/* The function does not change after this, so what parse() does not know can
 * be used. */
static void literal(struct line *l, const char *s)
{
	strcpy(l->text, s);
	l->nregs = 0;
}

/* The flags of CMP R,#0 in line i can come from the instruction before it.
 * C and V differ, so LT becomes MI, GE becomes PL, and GT and LE need the
 * comparison. */
static bool flags_of_result(int i)
{
	static const char *const operations[] = {
		"MOV", "MVN", "ADD", "SUB", "RSB", "AND", "ORR", "EOR", "BIC", 0
	};
	struct line *a = &line[i - 1];
	char s[2 * MAXTEXT], t[2 * MAXTEXT], op[4], *p;
	int k, pass;
	long long n;

	memcpy(op, a->text, 3);
	op[3] = '\0';
	if (a->kind != ALU || !computes(a) || a->reg[0] != line[i].reg[0]
	    || a->text[3] != ' ' || find(op, operations) < 0)
		return false;
	/* The assembler can use a load for another constant. */
	if (number(a, &n) && (n < 0 || n > 255))
		return false;
	for (pass = 0; pass < 2; pass++)
		for (k = i + 1; k < nlines; k++) {
			struct line *l = &line[k];

			if (l->uses & FLAGS) {
				if (!l->conditional)
					return false;
				print(l, s);
				p = l->kind == BRANCH ? s + 1 : strchr(s, '.') + 1;
				if (strncmp(p, "LT", 2) == 0)
					memcpy(p, "MI", 2);
				else if (strncmp(p, "GE", 2) == 0)
					memcpy(p, "PL", 2);
				else if (strncmp(p, "EQ", 2) != 0 && strncmp(p, "NE", 2) != 0)
					return false;
				if (pass == 1) {
					int to = l->to;
					unsigned live = l->live;

					set(l, s);
					l->to = to;
					l->live = live;
				}
			}
			if ((l->defs & FLAGS) && !l->conditional)
				break;
			if (!(l->live & FLAGS))
				break;
			if (l->kind == BRANCH || l->kind == LABEL || l->kind == RETURN)
				return false;
		}
	print(a, s);
	sprintf(t, "%s.S%s", op, s + 3);
	set(a, t);
	return true;
}

/* [Rn] of a word or a byte, and not Rn itself */
static bool plain_access(const struct line *l)
{
	return (l->kind == LOAD || l->kind == STORE) && l->nregs == 2 && !l->conditional
	    && l->reg[0] != l->reg[1] && l->reg[1] != SP
	    && (strcmp(l->text + 3, " \1,[\2]") == 0
		|| strcmp(l->text + 3, ".B \1,[\2]") == 0);
}

/* Rn becomes Rn + n, 0 < |n| < 4096 */
static bool steps(const struct line *l, long long *n)
{
	bool sub = is(l, "SUB", 2);

	if ((!sub && !is(l, "ADD", 2)) || l->reg[0] != l->reg[1] || l->reg[0] == SP
	    || !number(l, n) || *n <= 0 || *n >= 4096)
		return false;
	if (sub)
		*n = -*n;
	return true;
}

/* ADD Rn,Rn,#n : .. : L: LDR Rd,[Rn], with BAL L before the loop: the access
 * also goes to that place, and L behind it. Then it can step Rn. */
static void step_in_loop(void)
{
	char s[2 * MAXTEXT];
	long long n;
	int i, k, first;

	for (first = 0; first + 2 < nlines; first++) {
		if (!steps(&line[first], &n))
			continue;
		/* the step goes behind what does not use Rn */
		for (i = first; i + 2 < nlines && !ends_block(&line[i + 1])
		    && !((line[i + 1].defs | line[i + 1].uses) & BIT(line[first].reg[0])); i++)
			;
		if (i + 2 >= nlines || line[i + 1].kind != LABEL
		    || !plain_access(&line[i + 2]) || line[i + 2].reg[1] != line[first].reg[0]
		    || references(i + 1) != 1)
			continue;
		for (k = 0; line[k].kind != BRANCH || line[k].to != i + 1; k++)
			;
		if (line[k].conditional || line[k].table)
			continue;
		if (i > first) {
			print(&line[first], s);
			insert(i + 1, s);
			erase(first);
			if (k > first)
				k--;
			if (k > i)
				k++;
		}
		print(&line[i + 2], s);
		erase(i + 2);
		insert(i + 1, s);
		insert(k, s);
		analyze();
	}
}

static void shorten(void)
{
	int i;
	long long n, m;
	char a[MAXTEXT], b[MAXTEXT], s[3 * MAXTEXT];

	for (i = 1; i < nlines; i++)
		if (is(&line[i], "CMP", 1) && number(&line[i], &n) && n == 0) {
			struct line *move = &line[i - 1];

			/* MOV Rd,Rs : CMP Rs,#0 */
			if (is(move, "MOV", 2) && strlen(move->text) == 7
			    && move->reg[1] == line[i].reg[0] && move->reg[0] < SP
			    && move->reg[1] < SP) {
				line[i].reg[0] = move->reg[0];
				masks(&line[i]);
				analyze();
			}
			if (flags_of_result(i)) {
				erase(i--);
				analyze();
			}
		}
	step_in_loop();
	/* a jump to a return */
	for (i = 0; i < nlines; i++)
		if (line[i].kind == BRANCH && !line[i].conditional && !line[i].table
		    && line[i].to + 1 < nlines && line[line[i].to + 1].kind == RETURN) {
			print(&line[line[i].to + 1], s);
			if (strncmp(s, "LDMFD ", 6) == 0) {
				set(&line[i], s);
				analyze();
			}
		}
	for (i = 0; i + 1 < nlines; i++) {
		struct line *l = &line[i], *next = &line[i + 1];

		/* two words */
		if (symbol(l, a, &n) && symbol(next, b, &m) && strcmp(a, b) == 0
		    && (m - n == 4 || n - m == 4)
		    && (m > n) == (next->reg[0] > l->reg[0])) {
			int low = m > n ? l->reg[0] : next->reg[0];
			int high = m > n ? next->reg[0] : l->reg[0];

			if (n > m)
				n = m;
			sprintf(s, n != 0 ? "ADR R%d,%s%+lld" : "ADR R%d,%s", high, a, n);
			literal(l, s);
			sprintf(s, "LDMIA R%d,{R%d,R%d}", high, low, high);
			literal(next, s);
			i++;
			continue;
		}
		if (((word(l, LOAD, &n) && word(next, LOAD, &m)
			&& l->reg[0] != l->reg[1])
		     || (word(l, STORE, &n) && word(next, STORE, &m)))
		    && l->reg[1] == next->reg[1]
		    && ((n == 0 && m == 4 && l->reg[0] < next->reg[0])
			|| (n == 4 && m == 0 && l->reg[0] > next->reg[0]))) {
			int low = n == 0 ? l->reg[0] : next->reg[0];
			int high = n == 0 ? next->reg[0] : l->reg[0];

			sprintf(s, "%s R%d,{R%d,R%d}", l->kind == LOAD ? "LDMIA" : "STMIA",
			    l->reg[1], low, high);
			literal(l, s);
			erase(i + 1);
			continue;
		}
		/* drop words into registers that are free */
		if (drops(l, &n) && n > 0 && n <= 12
		    && (next->kind == POP || next->kind == RETURN)
		    && next->nregs > 1) {
			unsigned regs = 0;
			int lowest = next->reg[1], r;

			for (r = 2; r < next->nregs; r++)
				if (next->reg[r] < lowest)
					lowest = next->reg[r];
			for (r = lowest - 1; r >= 0 && n > 0; r--)
				if ((SCRATCH & BIT(r))
				    && !((next->live | next->uses | next->defs) & BIT(r))) {
					regs |= BIT(r);
					n -= 4;
				}
			if (n == 0) {
				print(next, b);
				strcpy(s, "LDMFD R12<,{");
				for (r = 0; r < lowest; r++)
					if (regs & BIT(r))
						sprintf(s + strlen(s), "R%d,", r);
				strcat(s, strchr(b, '{') + 1);
				literal(next, s);
				erase(i);
				continue;
			}
		}
		/* new arguments take the place of the old ones */
		if (drops(l, &n) && next->kind == PUSH && n == 4 * (next->nregs - 1)) {
			print(next, s);
			if (next->nregs == 2)
				sprintf(s, "STR R%d,[R12]", next->reg[1]);
			else {
				sprintf(b, "%s", strchr(s, '{'));
				sprintf(s, "STMIA R12,%s", b);
			}
			literal(l, s);
			erase(i + 1);
			continue;
		}
		/* store and step */
		if (((l->kind == STORE && l->nregs == 2) || (l->kind == LOAD && l->nregs == 2
			&& l->reg[0] != l->reg[1]))
		    && !l->conditional && l->reg[0] != l->reg[1]
		    && (strncmp(l->text + 3, " \1,[\2]", 7) == 0
			|| strncmp(l->text + 3, ".B \1,[\2]", 9) == 0)
		    && l->text[strlen(l->text) - 1] == ']'
		    && l->reg[1] != SP && (is(next, "ADD", 2) || is(next, "SUB", 2))
		    && next->reg[0] == l->reg[1] && next->reg[1] == l->reg[1]
		    && number(next, &n) && n > 0 && n < 4096) {
			print(l, b);
			sprintf(s, "%s,#%s%lld", b, next->text[0] == 'S' ? "-" : "", n);
			literal(l, s);
			erase(i + 1);
		}
	}
	/* step, then load or store */
	for (i = 0; i + 1 < nlines; i++)
		if (steps(&line[i], &n) && plain_access(&line[i + 1])
		    && line[i + 1].reg[1] == line[i].reg[0]) {
			print(&line[i + 1], b);
			sprintf(strchr(b, ']'), ",#%lld]<", n);
			literal(&line[i], b);
			erase(i + 1);
		}
}

/* Add the branches of the switches. */
static bool switches(void)
{
	char s[MAXTEXT];
	int i, k, n = 0;

	for (i = 0; i < nlines; i++)
		if (line[i].table) {
			n++;
			for (k = 0; k < ncases; k++) {
				sprintf(s, "%s %s", k == ncases - 1 ? "BLAST" : "BTAB", cases[k]);
				insert(++i, s);
			}
		}
	return n == tables;
}

/* CMP Rn,#n with a number of its own, and the branch after it */
static bool test_and_branch(int i, long long *n, char *condition)
{
	const struct line *b = &line[i + 1];

	if (i + 1 >= nlines || !is(&line[i], "CMP", 1) || line[i].conditional
	    || !number(&line[i], n) || *n < 0 || b->kind != BRANCH || !b->conditional
	    || b->table || b->text[0] != 'B' || strlen(b->text) < 4 || b->text[3] != ' ')
		return false;
	memcpy(condition, b->text + 1, 2);
	condition[2] = '\0';
	return true;
}

/* a <= x && x <= b is one comparison: (unsigned)(x - a) <= b - a */
static void ranges(void)
{
	static const int scratch[] = { 8, 3, 2, 1, 0 };
	char low[3], high[3], s[2 * MAXTEXT];
	long long a, b, n;
	int i, k, r, t;

	for (i = 0; i + 4 < nlines; i++) {
		struct line *next = &line[i + 4];
		const char *condition;
		bool same;

		if (!test_and_branch(i, &a, low) || !test_and_branch(i + 2, &b, high)
		    || strcmp(low, "LT") != 0 || line[i].reg[0] != line[i + 2].reg[0]
		    || (line[i + 3].live & FLAGS) || a > 255 || b - a > 255 || b <= a)
			continue;
		same = strcmp(line[i + 1].target, line[i + 3].target) == 0;
		if (same && strcmp(high, "GT") == 0)
			condition = "HI";
		else if (same && strcmp(high, "GE") == 0)
			condition = "CS";
		else if (next->kind != LABEL || strcmp(next->target, line[i + 1].target) != 0)
			continue;
		else if (strcmp(high, "LE") == 0)
			condition = "LS";
		else if (strcmp(high, "LT") == 0)
			condition = "CC";
		else
			continue;
		r = t = line[i].reg[0];
		if (a != 0) {
			/* the difference may be needed anyway */
			t = -1;
			if (is(next, "SUB", 2) && next->reg[1] == r && next->reg[0] < SP
			    && number(next, &n) && n == a
			    && !(line[i + 3].live & BIT(next->reg[0]))) {
				t = next->reg[0];
				erase(i + 4);
			} else if (!(line[i + 3].live & BIT(r)))
				t = r;
			for (k = 0; t < 0 && k < 5; k++)
				if (!(line[i + 3].live & BIT(scratch[k])))
					t = scratch[k];
			if (t < 0)
				continue;
		}
		sprintf(s, "B%s %s", condition, line[i + 3].target);
		set(&line[i + 3], s);
		sprintf(s, "CMP R%d,#%lld", t, b - a);
		set(&line[i + 2], s);
		erase(i + 1);
		if (a != 0) {
			sprintf(s, "SUB R%d,R%d,#%lld", t, r, a);
			set(&line[i], s);
		} else
			erase(i);
		analyze();
	}
}

/* MOV Rd,#n where Rd is already n */
static void repeated_numbers(void)
{
	bool known[SP];
	long long value[SP], n;
	int i, r;

	memset(known, 0, sizeof known);
	for (i = 0; i < nlines; i++) {
		struct line *l = &line[i];

		if (l->kind == LABEL || l->kind == CALL || l->table) {
			memset(known, 0, sizeof known);
			continue;
		}
		if (loads_number(l, &n) && !l->conditional && !(l->defs & FLAGS)
		    && l->reg[0] < SP) {
			r = l->reg[0];
			if (known[r] && value[r] == n) {
				erase(i--);
				continue;
			}
			known[r] = true;
			value[r] = n;
			continue;
		}
		for (r = 0; r < SP; r++)
			if (l->defs & BIT(r))
				known[r] = false;
	}
	analyze();
}

/* An ordinary line that is the same in two places */
static bool same_line(const struct line *a, const struct line *b)
{
	return a->kind != LABEL && a->kind != BRANCH && a->kind != RETURN
	    && a->kind == b->kind && a->nregs == b->nregs && !a->table && !b->table
	    && strcmp(a->text, b->text) == 0
	    && memcmp(a->reg, b->reg, a->nregs * sizeof a->reg[0]) == 0;
}

/* X ; BAL L ; ... ; X ; L: needs X only once. */
static void share_tails(void)
{
	static int names;
	char s[2 * MAXTEXT], name[MAXTEXT];
	int i, n, t;

	for (i = 1; i < nlines; i++) {
		if (line[i].kind != BRANCH || line[i].conditional || line[i].table)
			continue;
		t = line[i].to;
		while (t > 0 && line[t - 1].kind == LABEL)
			t--;
		for (n = 0; i - n > 0 && t - n > 0; n++)
			if (!same_line(&line[i - n - 1], &line[t - n - 1]))
				break;
		if (n > 0 && strlen(line[i].target) < 30) {
			sprintf(name, "%sj%d", line[i].target, ++names);
			sprintf(s, "BAL %s", name);
			set(&line[i], s);
			sprintf(s, "%s:", name);
			insert(t - n, s);
			if (t - n <= i)
				i++;
			while (n-- > 0)
				erase(--i);
			analyze();
		}
		/* Bcc A ; BAL L ; A: */
		if (i > 0 && i + 1 < nlines && line[i - 1].kind == BRANCH
		    && line[i - 1].conditional && !line[i - 1].table
		    && line[i + 1].kind == LABEL
		    && strcmp(line[i + 1].target, line[i - 1].target) == 0) {
			memcpy(name, line[i - 1].text + 1, 2);
			name[2] = '\0';
			n = find(name, conditions);
			if (n < 0)
				continue;
			sprintf(s, "B%s %s", inverse[n], line[i].target);
			set(&line[i - 1], s);
			erase(i--);
			analyze();
		}
	}
	unused_labels();
}

/* The function is complete. */
/* RSB Rt,Ra,#0 : ADD Rd,Rt,Rb is SUB Rd,Rb,Ra. */
static void negations(void)
{
	int i, k, other;
	long long n;
	char s[MAXTEXT];

	for (i = 0; i < nlines; i++) {
		struct line *l = &line[i], *m;

		if (!is(l, "RSB", 2) || l->conditional || !number(l, &n) || n != 0
		    || l->reg[0] == l->reg[1])
			continue;
		k = last_use(i, l->reg[0]);
		if (k <= i || modified(i, k, l->reg[0]))
			continue;
		m = &line[k];
		if (!is(m, "ADD", 3) || m->conditional
		    || strcmp(m->text, "ADD \1,\2,\3") != 0
		    || m->reg[1] == m->reg[2])
			continue;
		other = m->reg[1] == l->reg[0] ? m->reg[2] : m->reg[1];
		if (other >= SP || m->reg[0] >= SP || l->reg[1] >= SP)
			continue;
		for (n = i + 1; n < k; n++)
			if ((line[n].uses & BIT(l->reg[0]))
			    || (line[n].defs & BIT(l->reg[1])))
				break;
		if (n < k)
			continue;
		sprintf(s, "SUB R%d,R%d,R%d", m->reg[0], other, l->reg[1]);
		set(m, s);
		erase(i--);
		analyze();
	}
}

/* a[n++]: MOV Rt,Rn : ADD Rn,Rn,#k : .. Rt .. is .. Rn .. : ADD Rn,Rn,#k if
 * nothing else needs the new value before. */
static void later_steps(void)
{
	int i, k, last, from, to;
	long long n;
	char s[2 * MAXTEXT];

	for (i = 0; i + 2 < nlines; i++) {
		if (!is(&line[i], "MOV", 2) || strcmp(line[i].text, "MOV \1,\2") != 0
		    || line[i].conditional || line[i].reg[0] >= SP || line[i].reg[1] >= SP
		    || !steps(&line[i + 1], &n) || line[i + 1].conditional
		    || (line[i + 1].defs & FLAGS)
		    || line[i + 1].reg[0] != line[i].reg[1])
			continue;
		from = line[i].reg[0];
		to = line[i].reg[1];
		if (from == to)
			continue;
		last = last_use(i, from);
		if (last <= i + 1 || modified(i, last, from) || ends_block(&line[last]))
			continue;
		for (k = i + 2; k <= last; k++)
			if ((line[k].uses | line[k].defs) & BIT(to))
				break;
		if (k <= last)
			continue;
		save(i, last);
		if (!rename_value(i, last, from, to)) {
			restore(i, last);
			continue;
		}
		print(&line[i + 1], s);
		insert(last + 1, s);
		erase(i + 1);
		erase(i);
		analyze();
		i--;
	}
}

/* while (n--): MOV Rt,Rn : SUB Rn,Rn,#1 : CMP Rt,#0 : BNE. The subtraction
 * has no borrow if n was not 0. */
static void count_down(void)
{
	static const char *const from[] = { "NE", "EQ", "HI", "LS", "GT", "LE", 0 };
	static const char *const to[] = { "CS", "CC", "CS", "CC", "GE", "LT" };
	char condition[3], s[2 * MAXTEXT];
	int i, k, target;
	unsigned live;
	long long n;

	for (i = 0; i + 3 < nlines; i++) {
		struct line *move = &line[i], *step = &line[i + 1];
		struct line *b = &line[i + 3];

		if (!is(move, "MOV", 2) || strcmp(move->text, "MOV \1,\2") != 0
		    || move->conditional || move->reg[0] == move->reg[1]
		    || !is(step, "SUB", 2) || step->conditional
		    || step->reg[0] != move->reg[1] || step->reg[1] != move->reg[1]
		    || !number(step, &n) || n != 1
		    || !test_and_branch(i + 2, &n, condition) || n != 0
		    || line[i + 2].reg[0] != move->reg[0]
		    || (b->live & (FLAGS | BIT(move->reg[0])))
		    || (k = find(condition, from)) < 0)
			continue;
		print(b, s);
		memcpy(s + 1, to[k], 2);
		target = b->to;
		live = b->live;
		set(b, s);
		b->to = target;
		b->live = live;
		sprintf(s, "SUB.S R%d,R%d,#1", step->reg[0], step->reg[1]);
		set(step, s);
		erase(i + 2);
		erase(i);
		analyze();
	}
}

/* How often does a loop run that starts with n, adds step and ends with the
 * test in line test and the branch after it? 0 if this is not known. */
static int turns(int test, long long n, long long step)
{
	enum { MANY = 70000 };
	long long m;
	bool taken;
	int count;

	if (!number(&line[test], &m))
		return 0;
	for (count = 1; count < MANY; count++) {
		n += step;
		if (n > 0x7FFFFFFFL || !outcome(&line[test + 1], n, m, &taken))
			return 0;
		if (!taken)
			return count;
	}
	return 0;
}

/* A register that only counts how often a loop runs: MOV R,#a : L: .. :
 * ADD R,R,#b : .. : CMP R,#c : Bcc L. Count down to 0 with one instruction. */
static void only_counts(void)
{
	int first, last, i, start, add, count;
	long long n, step;
	char s[2 * MAXTEXT];

	for (last = 2; last + 1 < nlines; last++) {
		unsigned r;

		if (line[last].kind != BRANCH || !line[last].conditional || line[last].table
		    || (first = line[last].to) >= last - 1 || (line[last].live & FLAGS)
		    || !is(&line[last - 1], "CMP", 1) || line[last - 1].conditional)
			continue;
		r = line[last - 1].reg[0];
		if (r >= SP || entry(first, last) != first)
			continue;
		add = -1;
		for (i = first; i <= last; i++) {
			const struct line *l = &line[i];

			if (l->kind == BRANCH && (l->to < first || l->to > last)
			    && (line[l->to].live & BIT(r)))
				break;
			if (i == last - 1 || !((l->defs | l->uses) & BIT(r)))
				continue;
			if (add >= 0 || !is(l, "ADD", 2) || l->conditional
			    || l->reg[0] != (int) r || l->reg[1] != (int) r
			    || !number(l, &step) || step <= 0)
				break;
			add = i;
		}
		if (i <= last || add < 0
		    || ((line[last + 1].uses | (line[last + 1].live & ~line[last + 1].defs))
		    & BIT(r)))
			continue;
		for (i = add + 1; i < last - 1; i++)
			if (line[i].kind == LABEL || line[i].kind == BRANCH
			    || line[i].kind == RETURN || line[i].table)
				break;
		if (i < last - 1 || (start = number_from(first, r, &n)) < 0)
			continue;
		for (i = start + 1; i < first; i++)
			if (line[i].uses & BIT(r))
				break;
		if (i < first || (count = turns(last - 1, n, step)) == 0 || size_of(count) > 4)
			continue;
		sprintf(s, "MOV R%d,#%d", r, count);
		set(&line[start], s);
		sprintf(s, "SUB.S R%d,R%d,#1", r, r);
		set(&line[last - 1], s);
		sprintf(s, "BNE %s", line[last].target);
		set(&line[last], s);
		erase(add);
		last--;
		analyze();
	}
}

/* LDRSB or LDRSH Rr whose only use is line test */
static int signed_load(int test, int r)
{
	int i, k;

	for (i = test - 1; i >= 0 && !ends_block(&line[i]); i--)
		if (line[i].defs & BIT(r))
			break;
	if (i < 0 || ends_block(&line[i]) || line[i].kind != LOAD || line[i].conditional
	    || line[i].reg[0] != r || (line[i].defs & ~BIT(r))
	    || (strncmp(line[i].text, "LDRSB ", 6) != 0
		&& strncmp(line[i].text, "LDRSH ", 6) != 0)
	    || last_use(i, r) != test)
		return -1;
	for (k = i + 1; k < test; k++)
		if (line[k].uses & BIT(r))
			return -1;
	return i;
}

/* Two bytes are equal with or without their signs. Without, more addresses are
 * possible, and the value may be in a register already. */
static void equal_parts(void)
{
	int i, k, n, at[2], length[2];
	long long m;
	char s[2 * MAXTEXT];

	for (i = 1; i + 1 < nlines; i++) {
		const struct line *b = &line[i + 1];

		if (line[i].conditional || b->kind != BRANCH || !b->conditional || b->table
		    || (b->live & FLAGS) || (strncmp(b->text, "BEQ ", 4) != 0
			&& strncmp(b->text, "BNE ", 4) != 0))
			continue;
		if (is(&line[i], "CMP", 1) && number(&line[i], &m) && m >= 0 && m <= 127)
			n = 1;
		else if (is(&line[i], "CMP", 2) && strcmp(line[i].text, "CMP \1,\2") == 0
		    && line[i].reg[0] != line[i].reg[1])
			n = 2;
		else
			continue;
		for (k = 0; k < n; k++) {
			if ((at[k] = signed_load(i, line[i].reg[k])) < 0)
				break;
			length[k] = line[at[k]].text[4];
		}
		if (k < n || (n == 2 && length[0] != length[1]))
			continue;
		for (k = 0; k < n; k++) {
			char rest[2 * MAXTEXT];

			print(&line[at[k]], rest);
			sprintf(s, "%s%s", length[k] == 'B' ? "LDR.B" : "LDRH", rest + 5);
			set(&line[at[k]], s);
		}
		analyze();
	}
}

/* The same address in both loads, and the same size */
static bool same_load(const struct line *a, const struct line *b)
{
	int i;

	if (a->nregs != b->nregs || strcmp(a->text, b->text) != 0)
		return false;
	for (i = 1; i < a->nregs; i++)
		if (a->reg[i] != b->reg[i])
			return false;
	return true;
}

/* A line after which a loaded value may be another one */
static bool may_store(const struct line *l)
{
	return l->kind == STORE || l->kind == PUSH || l->kind == CALL || l->kind == RETURN
	    || l->table;
}

/* Line at starts what is only reached from the branch after line from, which
 * loads a value: look for the same load there. */
static bool load_again(int from, int at)
{
	const struct line *l = &line[from];
	int k, r = l->reg[0];
	char s[MAXTEXT];

	for (k = at; k < nlines; k++) {
		struct line *m = &line[k];

		if (may_store(m) || m->kind == LABEL || m->kind == BRANCH)
			return false;
		if (m->kind == LOAD && !m->conditional && same_load(l, m)) {
			if (m->reg[0] == r)
				erase(k);
			else {
				sprintf(s, "MOV R%d,R%d", m->reg[0], r);
				set(m, s);
			}
			analyze();
			return true;
		}
		if (m->defs & l->defs || m->defs & l->uses)
			return false;
	}
	return false;
}

/* if (*p != 0 && *p != x): the second load is not necessary. */
static void loaded_before_branch(void)
{
	int i, k, to;

	if (marked)
		return;
	for (i = 0; i < nlines; i++) {
		const struct line *l = &line[i];

		if (l->kind != LOAD || l->conditional || l->nregs < 2 || l->reg[0] >= SP
		    || l->defs != BIT(l->reg[0]) || (l->uses & BIT(l->reg[0])))
			continue;
		for (k = i + 1; k < nlines && line[k].kind != BRANCH && line[k].kind != LABEL
		    && !may_store(&line[k]) && !(line[k].defs & (l->defs | l->uses)); k++)
			;
		if (k + 1 >= nlines || line[k].kind != BRANCH || !line[k].conditional
		    || line[k].table)
			continue;
		if (load_again(i, k + 1)) {
			i--;
			continue;
		}
		to = line[k].to;
		if (to > 0 && references(to) == 1 && (line[to - 1].kind == RETURN
			|| (line[to - 1].kind == BRANCH && !line[to - 1].conditional)
			|| to - 1 == k)
		    && load_again(i, to + 1))
			i = -1;
	}
}

/* The same comparison again after a branch */
static void same_tests(void)
{
	int i, k;

	for (i = 0; i + 2 < nlines; i++) {
		if (line[i].kind != COMPARE || line[i].conditional)
			continue;
		for (k = i + 1; k < nlines && line[k].kind == BRANCH
		    && line[k].conditional && !line[k].table; k++)
			;
		if (k > i + 1 && k < nlines && line[k].kind == COMPARE
		    && !line[k].conditional && same_line(&line[i], &line[k])) {
			erase(k);
			analyze();
			i--;
		}
	}
}

/* Return the line that takes back what line i pushes, if this is on every path
 * and nothing else can see the value on the stack; or -1. */
static int taken_back(int i)
{
	enum { SPAN = 200, UNKNOWN = -1 };
	int depth[SPAN + 1];
	int k, d = 0, n, lowest = i + 1, highest = i;
	long long bytes;

	for (k = 0; k <= SPAN; k++)
		depth[k] = UNKNOWN;
	for (k = i + 1; k < nlines && k - i <= SPAN; k++) {
		const struct line *l = &line[k];

		if (d == UNKNOWN)
			d = depth[k - i];
		if (d == UNKNOWN || (depth[k - i] != UNKNOWN && depth[k - i] != d))
			return -1;
		depth[k - i] = d;
		if (l->kind == CALL || l->kind == RETURN || l->table)
			return -1;
		if (l->kind == BRANCH) {
			if (l->to <= i || l->to - i > SPAN)
				return -1;
			if (depth[l->to - i] != UNKNOWN && depth[l->to - i] != d)
				return -1;
			depth[l->to - i] = d;
			if (l->to > highest)
				highest = l->to;
			if (!l->conditional)
				d = UNKNOWN;
			continue;
		}
		n = l->nregs - 1;
		if (l->kind == PUSH)
			d += n;
		else if (l->kind == POP) {
			if (d == 0) {
				if (n != 1 || highest > k)
					return -1;
				break;
			}
			d -= n;
		} else if ((l->defs | l->uses) & BIT(SP)) {
			if (!is(l, "ADD", 2) || l->reg[0] != SP || l->reg[1] != SP
			    || !number(l, &bytes) || bytes < 0 || bytes % 4 != 0
			    || bytes > 4 * d)
				return -1;
			d -= bytes / 4;
		}
		if (d < 0)
			return -1;
	}
	if (k >= nlines || k - i > SPAN)
		return -1;
	for (n = 0; n < nlines; n++)
		if ((n < i || n > k) && line[n].kind == BRANCH && line[n].to >= lowest
		    && line[n].to <= k)
			return -1;
	return k;
}

/* Keep a value in a register that is free instead of on the stack. What the
 * prologue saves is not such a value. */
static void park(const struct frame *f)
{
	static const int order[] = { 3, 2, 1, 0, 8, 4, 5, 6, 7, 9, 10 };
	int i, k, a, b, r;
	unsigned changed, busy, n;
	char s[2 * MAXTEXT];

	for (i = f->body; i < nlines; i++) {
		if (line[i].kind != PUSH || line[i].nregs != 2 || line[i].reg[1] >= SP
		    || (k = taken_back(i)) < 0 || line[k].reg[1] >= SP)
			continue;
		a = line[i].reg[1];
		b = line[k].reg[1];
		/* the assembler can change R11 */
		changed = BIT(11);
		busy = line[i].live | BIT(11);
		for (r = i + 1; r < k; r++) {
			changed |= line[r].defs;
			busy |= line[r].defs | line[r].uses | line[r].live;
		}
		if (!(changed & BIT(a)))
			r = a;
		else if (!(busy & BIT(b)))
			r = b;
		else {
			r = -1;
			for (n = 0; n < sizeof order / sizeof *order; n++)
				if ((SCRATCH | f->saved) & ~busy & BIT(order[n])) {
					r = order[n];
					break;
				}
			if (r < 0)
				continue;
		}
		if (r == b)
			erase(k);
		else {
			sprintf(s, "MOV R%d,R%d", b, r);
			set(&line[k], s);
		}
		if (r == a)
			erase(i--);
		else {
			sprintf(s, "MOV R%d,R%d", r, a);
			set(&line[i], s);
		}
		analyze();
	}
}

static bool improve(void)
{
	struct frame f;
	char s[2 * MAXTEXT];
	int i;

	if (unknown || nlines == 0 || nlines > MAXLINES || !switches()
	    || (line[nlines - 1].kind != RETURN && (line[nlines - 1].kind != BRANCH
		|| line[nlines - 1].conditional))
	    || !analyze() || !prologue(&f))
		return false;
	/* only this puts a part of the result in R2 */
	three = false;
	for (i = 0; i < nlines; i++)
		if (line[i].kind == POP && line[i].nregs == 4 && line[i].reg[3] == 2)
			three = true;
	for (i = 0; i < nlines; i++)
		if (line[i].kind == RETURN) {
			line[i].uses = 0;
			masks(&line[i]);
		}
	unused_labels();
	constant_loads();
	known_branches();
	push_and_pop();
	reuse_loads();
	while (remove_copies())
		;
	divisions();
	while (remove_copies())
		;
	small_numbers();
	zeros();
	while (remove_copies())
		;
	small_numbers();
	zeros();
	if (prologue(&f)) {
		park(&f);
		while (remove_copies())
			;
	}
	combine();
	narrow_stores();
	multiples();
	joins();
	while (remove_copies())
		;
	later_steps();
	rotate();
	unused_labels();
	known_tests();
	unused_labels();
	pack();
	negations();
	/* Offer all registers to the loops. small_frame() returns the others. */
	if (has_loop() && prologue(&f)) {
		if (balanced(&f))
			save_registers(&f, SAVED);
		loops(f.saved);
		loops(f.saved);
		narrow_stores();
	}
	ranges();
	while (remove_copies())
		;
	repeated_numbers();
	share_tails();
	conditional();
	unused_labels();
	only_counts();
	count_down();
	equal_parts();
	loaded_before_branch();
	same_tests();
	if (prologue(&f)) {
		drop_later(&f);
		small_frame(&f);
	}
	analyze();
	shorten();
	for (i = 0; i < nlines; i++) {
		/* A call through a pointer. R15 is two instructions ahead: at the
		 * one after the jump. */
		if (i + 1 < nlines && line[i].kind == PUSH && line[i].nregs == 2
		    && line[i].reg[1] < SP && line[i + 1].kind == CALL
		    && strcmp(line[i + 1].target, ".cai") == 0) {
			printf("MOV R14,R15\nMOV R15,R%d\n", line[i].reg[1]);
			i++;
			continue;
		}
		if (!line[i].table || line[i].kind != BRANCH) {
			print(&line[i], s);
			puts(s);
		}
	}
	return true;
}

static void append(char **buffer, size_t *length, size_t *room, const char *s)
{
	size_t n = strlen(s);

	if (*length + n + 1 > *room) {
		*room = 2 * (*length + n + 1);
		*buffer = realloc(*buffer, *room);
		if (*buffer == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(*buffer + *length, s, n + 1);
	*length += n;
}

static void flush(void)
{
	if (!improve())
		fwrite(raw, 1, rawlength, stdout);
	if (asidelength != 0)
		fwrite(aside, 1, asidelength, stdout);
	rawlength = asidelength = 0;
	nlines = ncases = tables = 0;
	collecting = unknown = constants = marked = false;
}

void function_end(void)
{
	if (collecting)
		flush();
}

/* The labels 1:, 2: .. can be defined again and again, and 1F and 1B are the
 * next and the last 1:. Give each its own name. */
static int labels, forward[10], back[10];

static bool numbered(const char *s)
{
	return *s == ' ' && isdigit((unsigned char) s[1]) && strcmp(s + 2, ":\n") == 0;
}

static bool name_labels(char *s)
{
	size_t n = strlen(s);
	int d;

	if (*s == ' ') {
		d = s[1] - '0';
		if (forward[d] == 0)
			forward[d] = ++labels;
		back[d] = forward[d];
		forward[d] = 0;
		sprintf(s, "Iq%d:", back[d]);
	} else if (*s == 'B' && n > 3 && s[n - 3] == ' '
	    && isdigit((unsigned char) s[n - 2])) {
		d = s[n - 2] - '0';
		if (s[n - 1] == 'F') {
			if (forward[d] == 0)
				forward[d] = ++labels;
			sprintf(s + n - 2, "Iq%d", forward[d]);
		} else if (s[n - 1] == 'B' && back[d] != 0)
			sprintf(s + n - 2, "Iq%d", back[d]);
		else
			return false;
	}
	return true;
}

/* A line of a table with the label s. False if it is something else. */
static bool table_label(const char *s, bool first)
{
	size_t n = strcspn(s, "\n");
	int i;

	if (*s != 'I' || n >= sizeof *cases || strspn(s, "I0123456789abcdef") != n)
		return false;
	if (first)
		tables++;
	for (i = 0; i < ncases; i++)
		if (strncmp(cases[i], s, n) == 0 && cases[i][n] == '\0')
			return true;
	if (ncases == casesize) {
		casesize = casesize ? 2 * casesize : 64;
		cases = realloc(cases, casesize * sizeof *cases);
		if (cases == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(cases[ncases], s, n);
	cases[ncases++][n] = '\0';
	return true;
}

void function_line(const char *s)
{
	static bool first;	/* no label in this table yet */
	size_t n = strlen(s);
	char text[MAXTEXT + 16];

	find_constant(s);
	/* The constants that a function uses are written between its lines, in
	 * another section. They can as well come after it. */
	if (collecting && !constants && strncmp(s, ".sect ", 6) == 0
	    && strcmp(s, ".sect .text\n") != 0)
		constants = true;
	if (constants) {
		/* the address of a label: a branch can go there that is not seen */
		if (*s != '.')
			first = true;
		if (strncmp(s, ".data4\tI", 8) == 0 && table_label(s + 7, first))
			first = false;
		else if (strstr(s, "\tI") != 0 || strstr(s, " I") != 0 || strstr(s, ",I") != 0)
			unknown = true;
		append(&aside, &asidelength, &asidesize, s);
		if (strcmp(s, ".sect .text\n") == 0)
			constants = false;
		return;
	}
	/* a function starts with its frame and ends before a directive or the
	 * label of something else */
	if (collecting && *s != 'I' && !isupper((unsigned char) *s) && !numbered(s))
		flush();
	if (!collecting) {
		if (strncmp(s, "STMFD R12<,{", 12) != 0 || strstr(s, "R13,R14}") == 0) {
			fputs(s, stdout);
			return;
		}
		collecting = true;
		memset(forward, 0, sizeof forward);
		memset(back, 0, sizeof back);
	}
	/* the mark of the code generator has no other use */
	if (strcmp(s, "ORR R0,R0,#0\n") == 0) {
		marked = true;
		return;
	}
	append(&raw, &rawlength, &rawsize, s);
	if (unknown)
		return;
	if (n == 0 || n >= MAXTEXT || s[n - 1] != '\n' || nlines > MAXLINES) {
		unknown = true;
		return;
	}
	memcpy(text, s, n - 1);
	text[n - 1] = '\0';
	{
		struct line l;

		if (!name_labels(text) || !parse(text, &l))
			unknown = true;
		else
			insert(nlines, text);
	}
}
