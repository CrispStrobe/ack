/* Optimize the output of the Thumb code generator.
 *
 * mcg writes each instruction pattern on its own: a constant is in a pool of
 * its own with a jump around it, the address of a local variable is computed
 * for each access, and each jump is a BL, which reaches everything. Here a
 * whole function is read, improved and written with short jumps and with its
 * constants after it.
 *
 * Only functions of mcg are changed. They are known by the comment with the
 * size of the frame. A function with a line that is not understood is written
 * as it came, as is everything between functions.
 *
 * What is known about the code of mcg:
 * - R6 is a scratch register, R7 the frame pointer. LR is saved, so BL can be
 *   used as a jump; a BL to a label of the same function is one.
 * - Functions whose name starts with an underscore have their arguments on the
 *   stack and a result in R0 and R1. Others are helpers, with arguments and
 *   results in R0-R3 or, popped() in flow.c, on the stack. Both keep R4, R5
 *   and R7.
 * - A label whose address is used is entered from elsewhere: setjmp().
 */
#include <ctype.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "thumb.h"

struct insn *code;
int ncode;
static int codesize;
struct label *labels;
int nlabels;
static int labelsize;

static char **lines;		/* the whole input */
static int nlines;

static int serial;		/* of labels that are made here */

static void *more(void *p, size_t n)
{
	p = realloc(p, n);
	if (!p) {
		fprintf(stderr, "thumb top: out of memory\n");
		exit(1);
	}
	return p;
}

static char *copy(const char *s, size_t n)
{
	char *p = more(NULL, n + 1);

	memcpy(p, s, n);
	p[n] = 0;
	return p;
}

/* ---------- the list of instructions ---------- */

struct insn new_insn(enum kind kind, int rd, int rn, int rm, int32_t imm)
{
	struct insn i;

	memset(&i, 0, sizeof i);
	i.kind = kind;
	i.rd = rd;
	i.rn = rn;
	i.rm = rm;
	i.imm = imm;
	i.label = -1;
	masks(&i);
	return i;
}

void insert(int at, struct insn i)
{
	if (ncode == codesize) {
		codesize = codesize ? 2 * codesize : 256;
		code = more(code, codesize * sizeof *code);
	}
	memmove(code + at + 1, code + at, (ncode - at) * sizeof *code);
	code[at] = i;
	ncode++;
}

void delete(int at)
{
	code[at].size = -1;
}

bool deleted(int at)
{
	return code[at].size < 0;
}

bool compact(void)
{
	int i, n = 0;

	for (i = 0; i < ncode; i++)
		if (code[i].size >= 0)
			code[n++] = code[i];
	if (n == ncode)
		return false;
	ncode = n;
	return true;
}

int new_label(void)
{
	if (nlabels == labelsize) {
		labelsize = labelsize ? 2 * labelsize : 64;
		labels = more(labels, labelsize * sizeof *labels);
	}
	memset(&labels[nlabels], 0, sizeof *labels);
	return nlabels++;
}

/* ---------- names used elsewhere ---------- */

static const char **mentioned;
static int nmentioned, mentionedsize;

static int compare_names(const void *a, const void *b)
{
	return strcmp(*(const char *const *)a, *(const char *const *)b);
}

static bool is_name(int c)
{
	return isalnum(c) || c == '_' || c == '.';
}

/* All names in s that could be labels. */
static void mention(const char *s)
{
	while (*s) {
		const char *start = s;

		if (!is_name((unsigned char)*s)) {
			s++;
			continue;
		}
		while (is_name((unsigned char)*s))
			s++;
		if (isdigit((unsigned char)*start))
			continue;
		if (nmentioned == mentionedsize) {
			mentionedsize = mentionedsize ? 2 * mentionedsize : 256;
			mentioned = more(mentioned, mentionedsize * sizeof *mentioned);
		}
		mentioned[nmentioned++] = copy(start, s - start);
	}
}

static bool is_mentioned(const char *name)
{
	return nmentioned && bsearch(&name, mentioned, nmentioned,
		sizeof *mentioned, compare_names) != NULL;
}

/* ---------- reading ---------- */

static const char *const conditions[] = {
	"eq", "ne", "cs", "cc", "mi", "pl", "vs", "vc",
	"hi", "ls", "ge", "lt", "gt", "le", "hs", "lo", 0
};

/* The words of a line without its comment; at most 8. */
struct words
{
	char text[256];
	char *word[8];
	int n;
};

/* "adds r6, r6, #4" gives adds r6 r6 #4; [ and ] and = are words. */
static bool split(const char *line, struct words *w)
{
	char *out = w->text, *end = w->text + sizeof w->text - 2;
	const char *s = line;

	w->n = 0;
	for (;;) {
		while (isspace((unsigned char)*s) || *s == ',')
			s++;
		if (!*s || *s == '!' || (s[0] == '/' && s[1] == '/'))
			return true;
		if (w->n == 8)
			return false;
		w->word[w->n++] = out;
		if (*s == '{') {
			while (*s && *s != '}' && out < end)
				*out++ = *s++;
			if (*s++ != '}')
				return false;
		} else if (strchr("[]=", *s))
			*out++ = *s++;
		else
			while (*s && !isspace((unsigned char)*s) && !strchr(",[]=!{", *s)
			       && out < end)
				*out++ = *s++;
		if (out >= end || out == w->word[w->n - 1])
			return false;
		*out++ = 0;
	}
}

static int reg(const char *s)
{
	char *end;
	long n;

	if (strcmp(s, "sp") == 0)
		return SP;
	if (strcmp(s, "lr") == 0)
		return LR;
	if (s[0] != 'r' || !isdigit((unsigned char)s[1]))
		return -1;
	n = strtol(s + 1, &end, 10);
	return *end || n > 12 ? -1 : (int)n;
}

/* A number: a sum of decimal or hexadecimal numbers ("8-32"). */
static bool number(const char *s, int32_t *value)
{
	int64_t sum = 0;

	if (!*s)
		return false;
	while (*s) {
		char *end;
		int sign = 1;
		long long n;

		while (*s == '+' || *s == '-')
			if (*s++ == '-')
				sign = -sign;
		if (!isdigit((unsigned char)*s))
			return false;
		n = strtoll(s, &end, 0);
		if (n > 0xffffffffLL || (*end && *end != '+' && *end != '-'))
			return false;
		sum += sign * n;
		s = end;
	}
	if (sum < -0x80000000LL || sum > 0xffffffffLL)
		return false;
	*value = (int32_t)(uint32_t)sum;
	return true;
}

static bool immediate(const char *s, int32_t *value)
{
	return *s == '#' && number(s + 1, value);
}

static bool reglist(const char *s, unsigned *regs)
{
	*regs = 0;
	if (*s++ != '{')
		return false;
	while (*s) {
		char name[8];
		size_t n = strcspn(s, ", ");
		int r;

		if (n >= sizeof name)
			return false;
		memcpy(name, s, n);
		name[n] = 0;
		r = strcmp(name, "pc") == 0 ? PC : reg(name);
		if (r < 0 || (*regs & BIT(r)))
			return false;
		*regs |= BIT(r);
		s += n;
		while (*s == ',' || *s == ' ')
			s++;
	}
	return *regs != 0;
}

static const char *known(const char *name, const char *const *list)
{
	for (; *list; list++)
		if (strcmp(name, *list) == 0)
			return *list;
	return NULL;
}

static const char *const alus[] = {
	"ands", "eors", "adcs", "sbcs", "orrs", "muls", "bics", 0
};
static const char *const shifts[] = { "lsls", "lsrs", "asrs", 0 };
static const char *const extends[] = { "sxtb", "sxth", "uxtb", "uxth", 0 };
static const char *const compares[] = { "cmp", "cmn", "tst", 0 };
static const char *const loads[] = { "ldr", "ldrb", "ldrh", "ldrsb", "ldrsh", 0 };
static const char *const stores[] = { "str", "strb", "strh", 0 };

static bool low(int r)
{
	return r >= 0 && r <= 7;
}

/* Everything but labels and jumps, whose names are not known yet. */
static bool parse(struct words *w, struct insn *i)
{
	const char *op = w->word[0];
	char **a = w->word + 1;
	int n = w->n - 1, r0, r1, r2;
	int32_t v = 0;
	const char *name;

	r0 = n > 0 ? reg(a[0]) : -1;
	r1 = n > 1 ? reg(a[1]) : -1;
	r2 = n > 2 ? reg(a[2]) : -1;
	*i = new_insn(LABEL, -1, -1, -1, 0);

	if (strcmp(op, "push") == 0 || strcmp(op, "pop") == 0) {
		if (n != 1 || !reglist(a[0], &i->regs))
			return false;
		i->kind = op[1] == 'u' ? PUSH : i->regs & BIT(PC) ? RETURN : POP;
		return (i->regs & ~(LOW | BIT(op[1] == 'u' ? LR : PC))) == 0;
	}
	if (strcmp(op, "bx") == 0 || strcmp(op, "blx") == 0) {
		i->kind = op[1] == 'x' ? JUMPR : CALLR;
		i->rm = r0;
		return n == 1 && r0 >= 0 && r0 != SP;
	}
	if (strcmp(op, "mov") == 0 && n == 2 && strcmp(a[0], "pc") == 0) {
		i->kind = JUMPR;
		i->rm = r1;
		return r1 >= 0 && r1 != SP;
	}
	if ((name = known(op, loads)) != NULL || (name = known(op, stores)) != NULL) {
		bool load = op[0] == 'l';

		i->name = name;
		i->rd = r0;
		if (n == 3 && load && !name[3] && strcmp(a[1], "=") == 0) {
			i->kind = LDRC;
			if (!number(a[2], &i->imm)) {
				size_t length = strcspn(a[2], "+-");

				if (!number(a[2] + length, &i->imm))
					length = strlen(a[2]);
				i->sym = copy(a[2], length);
			}
			return low(r0);
		}
		if (n < 4 || strcmp(a[1], "[") != 0 || strcmp(a[n - 1], "]") != 0)
			return false;
		i->rn = r2;
		i->kind = load ? LOAD : STORE;
		if (n == 4)
			return low(r0) && low(r2);
		if (n != 5)
			return false;
		if (immediate(a[3], &i->imm))
			return low(r0) && (low(r2) || (r2 == SP && !name[3]));
		i->rm = reg(a[3]);
		i->kind = load ? LOADX : STOREX;
		return low(r0) && low(r2) && low(i->rm);
	}
	if (r0 < 0)
		return false;
	i->rd = r0;
	if (strcmp(op, "movs") == 0 && n == 2) {
		if (immediate(a[1], &i->imm)) {
			i->kind = MOVI;
			return low(r0) && i->imm >= 0 && i->imm <= 255;
		}
		i->kind = MOV;
		i->rm = r1;
		i->setflags = true;
		return low(r0) && low(r1);
	}
	if (strcmp(op, "mov") == 0 && n == 2) {
		i->kind = MOV;
		i->rm = r1;
		return r1 >= 0;
	}
	if (strcmp(op, "add") == 0 || (strcmp(op, "sub") == 0 && r0 == SP)) {
		int sign = op[0] == 'a' ? 1 : -1;

		if (n == 2 && r0 == SP && immediate(a[1], &v)) {
			i->kind = SPADJ;
			i->imm = sign * v;
			return v >= 0 && v <= 508 && v % 4 == 0;
		}
		if (sign < 0)
			return false;
		if (n == 3 && r1 == SP && immediate(a[2], &v)) {
			i->kind = ADDSP;
			i->imm = v;
			return low(r0) && v >= 0 && v <= 1020 && v % 4 == 0;
		}
		i->kind = ADDH;
		i->rm = n == 3 ? r2 : r1;
		return (n == 2 || (n == 3 && r0 == r1)) && i->rm >= 0;
	}
	if (strcmp(op, "adds") == 0 || strcmp(op, "subs") == 0) {
		int sign = op[0] == 'a' ? 1 : -1;

		if (!low(r0))
			return false;
		if (n == 2) {
			i->kind = ADDI;
			i->rn = r0;
			if (!immediate(a[1], &v) || v < 0 || v > 255)
				return false;
			i->imm = sign * v;
			return true;
		}
		if (n != 3 || !low(r1))
			return false;
		i->rn = r1;
		if (immediate(a[2], &v)) {
			i->kind = ADDI;
			i->imm = sign * v;
			return v >= 0 && v <= (r0 == r1 ? 255 : 7);
		}
		i->kind = sign > 0 ? ADD3 : SUB3;
		i->rm = r2;
		return low(r2);
	}
	if (strcmp(op, "rsbs") == 0) {
		i->kind = NEGS;
		i->rm = r1;
		return n == 3 && low(r0) && low(r1) && immediate(a[2], &v) && v == 0;
	}
	if ((name = known(op, compares)) != NULL && n == 2) {
		i->name = name;
		i->rn = r0;
		i->rd = -1;
		if (name[1] == 'm' && immediate(a[1], &i->imm)) {
			i->kind = CMPI;
			return low(r0) && name[2] == 'p' && i->imm >= 0 && i->imm <= 255;
		}
		i->kind = CMPR;
		i->rm = r1;
		return low(r0) && low(r1);
	}
	if (!low(r0) || !low(r1))
		return false;
	i->rm = r1;
	if (strcmp(op, "mvns") == 0 && n == 2) {
		i->kind = MVNS;
		return true;
	}
	if ((name = known(op, alus)) != NULL && n == 2) {
		i->kind = ALU;
		i->name = name;
		return true;
	}
	if ((name = known(op, extends)) != NULL && n == 2) {
		i->kind = EXTEND;
		i->name = name;
		return true;
	}
	if ((name = known(op, shifts)) != NULL) {
		i->name = name;
		if (n == 2) {
			i->kind = SHIFTR;
			return true;
		}
		i->kind = SHIFTI;
		if (n != 3 || !immediate(a[2], &i->imm))
			return false;
		/* a shift by nothing is a copy, whatever its name */
		if (i->imm == 0) {
			i->kind = MOV;
			i->setflags = true;
			return true;
		}
		return i->imm > 0 && i->imm <= (name[2] == 'l' && name[1] == 's' && name[0] == 'l' ? 31 : 32);
	}
	return false;
}

/* "name:" alone on a line. */
static bool is_label(const char *line, char *name, size_t size)
{
	struct words w;
	size_t n;

	if (!split(line, &w) || w.n != 1)
		return false;
	n = strlen(w.word[0]);
	if (n < 2 || n > size || w.word[0][n - 1] != ':')
		return false;
	memcpy(name, w.word[0], n - 1);
	name[n - 1] = 0;
	return true;
}

static int find_label(const char *name)
{
	int i;

	for (i = 0; i < nlabels; i++)
		if (labels[i].name && strcmp(labels[i].name, name) == 0)
			return i;
	return -1;
}

static void append(struct insn i)
{
	insert(ncode, i);
}

/* Lines from the one after the name to end. */
static bool read_function(int from, int end)
{
	int numbered[10], next[10];
	int n;

	ncode = nlabels = 0;
	for (n = 0; n < 10; n++) {
		numbered[n] = -1;
		next[n] = -1;
	}
	for (n = from; n < end; n++) {
		char name[256];

		if (is_label(lines[n], name, sizeof name) && !isdigit((unsigned char)name[0])) {
			int l = new_label();

			labels[l].name = copy(name, strlen(name));
			labels[l].entry = is_mentioned(name);
		}
	}
	for (n = from; n < end; n++) {
		struct words w;
		struct insn i;
		char name[256];

		if (!split(lines[n], &w))
			return false;
		if (w.n == 0)
			continue;
		i = new_insn(LABEL, -1, -1, -1, 0);
		if (is_label(lines[n], name, sizeof name)) {
			if (isdigit((unsigned char)name[0])) {
				int d = name[0] - '0';

				if (name[1])
					return false;
				i.label = next[d] >= 0 ? next[d] : new_label();
				numbered[d] = i.label;
				next[d] = -1;
			} else
				i.label = find_label(name);
			append(i);
			continue;
		}
		if (strcmp(w.word[0], ".ltorg") == 0)
			continue;
		if (w.word[0][0] == 'b' && w.n == 2 && w.word[0][1] != 'x'
		    && strcmp(w.word[0], "blx") != 0 && strcmp(w.word[0], "bics") != 0) {
			const char *to = w.word[1], *c = w.word[0] + 1;

			if (strcmp(c, "l") == 0)
				i.kind = CALL;
			else if (!*c)
				i.kind = JUMP;
			else {
				i.kind = BRANCH;
				for (i.cond = 0; conditions[i.cond]; i.cond++)
					if (strcmp(conditions[i.cond], c) == 0)
						break;
				if (!conditions[i.cond])
					return false;
				if (i.cond >= 14)
					i.cond -= 12;	/* hs, lo */
			}
			if (isdigit((unsigned char)to[0])) {
				int d = to[0] - '0';

				if ((to[1] != 'f' && to[1] != 'b') || to[2] || i.kind == CALL)
					return false;
				if (to[1] == 'f' && next[d] < 0)
					next[d] = new_label();
				i.label = to[1] == 'f' ? next[d] : numbered[d];
				if (i.label < 0)
					return false;
			} else {
				i.label = find_label(to);
				if (i.label >= 0) {
					if (i.kind == CALL)
						i.kind = JUMP;
				} else if (i.kind != CALL)
					return false;
				else {
					if (reg(to) >= 0)
						return false;
					i.sym = copy(to, strlen(to));
				}
			}
			append(i);
			continue;
		}
		if (!parse(&w, &i))
			return false;
		append(i);
	}
	for (n = 0; n < 10; n++)
		if (next[n] >= 0)
			return false;
	return ncode > 0;
}

/* ---------- writing ---------- */

static const char *const regnames[] = {
	"r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7",
	"r8", "r9", "r10", "r11", "r12", "sp", "lr", "pc"
};

static const char *label_name(int l)
{
	if (!labels[l].name) {
		char name[32];

		snprintf(name, sizeof name, ".top_%d", ++serial);
		labels[l].name = copy(name, strlen(name));
	}
	return labels[l].name;
}

static void write_list(unsigned regs)
{
	const char *comma = "{";
	int r;

	for (r = 0; r < 16; r++)
		if (regs & BIT(r)) {
			printf("%s%s", comma, regnames[r]);
			comma = ", ";
		}
	printf("}\n");
}

static void write_insn(const struct insn *i)
{
	const char *d = i->rd < 0 ? "" : regnames[i->rd];
	const char *n = i->rn < 0 ? "" : regnames[i->rn];
	const char *m = i->rm < 0 ? "" : regnames[i->rm];

	switch (i->kind) {
	case LABEL:
		if (labels[i->label].uses || labels[i->label].entry)
			printf("%s:\n", label_name(i->label));
		return;
	case LDRC:
		printf("ldr %s, %s\n", d, label_name(i->label));
		return;
	case MOVI:
		printf("movs %s, #%d\n", d, (int)i->imm);
		return;
	case MOV:
		printf("%s %s, %s\n", i->setflags ? "movs" : "mov", d, m);
		return;
	case ADD3:
	case SUB3:
		printf("%s %s, %s, %s\n", i->kind == ADD3 ? "adds" : "subs", d, n, m);
		return;
	case ADDI:
		if (i->rd == i->rn && (i->imm > 7 || i->imm < -7))
			printf("%s %s, #%d\n", i->imm < 0 ? "subs" : "adds", d, abs(i->imm));
		else
			printf("%s %s, %s, #%d\n", i->imm < 0 ? "subs" : "adds", d, n, abs(i->imm));
		return;
	case NEGS:
		printf("rsbs %s, %s, #0\n", d, m);
		return;
	case MVNS:
		printf("mvns %s, %s\n", d, m);
		return;
	case ALU:
	case SHIFTR:
	case EXTEND:
		printf("%s %s, %s\n", i->name, d, m);
		return;
	case SHIFTI:
		printf("%s %s, %s, #%d\n", i->name, d, m, (int)i->imm);
		return;
	case LOADM:
	case STOREM:
		printf("%s %s, ", i->kind == LOADM ? "ldmia" : "stmia", n);
		write_list(i->regs);
		return;
	case CMPI:
		printf("cmp %s, #%d\n", n, (int)i->imm);
		return;
	case CMPR:
		printf("%s %s, %s\n", i->name, n, m);
		return;
	case LOAD:
	case STORE:
		if (i->imm)
			printf("%s %s, [%s, #%d]\n", i->name, d, n, (int)i->imm);
		else
			printf("%s %s, [%s]\n", i->name, d, n);
		return;
	case LOADX:
	case STOREX:
		printf("%s %s, [%s, %s]\n", i->name, d, n, m);
		return;
	case ADDH:
		if (i->rd == SP)
			printf("add sp, sp, %s\n", m);
		else
			printf("add %s, %s\n", d, m);
		return;
	case SPADJ:
		printf("%s sp, #%d\n", i->imm < 0 ? "sub" : "add", abs(i->imm));
		return;
	case ADDSP:
		printf("add %s, sp, #%d\n", d, (int)i->imm);
		return;
	case PUSH:
		printf("push ");
		write_list(i->regs);
		return;
	case POP:
	case RETURN:
		printf("pop ");
		write_list(i->regs);
		return;
	case CALL:
		printf("bl %s\n", i->sym);
		return;
	case CALLR:
		printf("blx %s\n", m);
		return;
	case JUMPR:
		/* a label in a function has no Thumb bit */
		printf(i->rm == LR ? "bx %s\n" : "mov pc, %s\n", m);
		return;
	case JUMP:
		printf("%s %s\n", i->size == 4 ? "bl" : "b", label_name(i->label));
		return;
	case BRANCH:
		/* too far: the opposite condition skips a jump */
		if (i->size > 2)
			printf("b%s 1f\n%s %s\n1:\n", conditions[i->cond ^ 1],
				i->size == 6 ? "bl" : "b", label_name(i->label));
		else
			printf("b%s %s\n", conditions[i->cond], label_name(i->label));
		return;
	case SKIPPOOL:
		printf("b 1f\n");
		/* fall through */
	case POOL: {
		const struct insn *user;
		int l = i->label;

		/* the constants between label and imm are here */
		if (l < 0)
			break;
		printf(".align 4\n");
		for (; l < i->imm; l++) {
			for (user = code; user < code + ncode; user++)
				if (user->kind == LDRC && user->label == l)
					break;
			if (user == code + ncode)
				continue;
			if (user->sym && user->imm)
				printf("%s: .data4 %s%+d\n", label_name(l), user->sym,
					(int)user->imm);
			else if (user->sym)
				printf("%s: .data4 %s\n", label_name(l), user->sym);
			else
				printf("%s: .data4 %d\n", label_name(l), (int)user->imm);
		}
		break;
	}
	}
	if (i->kind == SKIPPOOL)
		printf("1:\n");
}

/* ---------- a function ---------- */

/* What this file has, and what calls it: args.c. */
struct function
{
	const char *name, *entry;
	int words;			/* arguments in registers */
	int place[4];			/* and these are the registers */
	bool stack;			/* something can need the other entry */
	bool used;			/* a call uses the entry for registers */
};

static struct function *functions;
static int nfunctions;

static struct function *find_function(const char *name)
{
	int i;

	for (i = 0; i < nfunctions; i++)
		if (strcmp(functions[i].name, name) == 0)
			return &functions[i];
	return NULL;
}

int register_entry(const char *name, const char **entry, const int **place)
{
	struct function *f = find_function(name);

	if (!f || !f->used)
		return 0;
	*entry = f->entry;
	*place = f->place;
	return f->words;
}

/* The start of the work: what is in the registers, without the stack. */
static void settle(void)
{
	int round;

	for (round = 0; round < 20; round++) {
		bool changed = clean_jumps();

		changed |= improve_values();
		changed |= remove_dead();
		if (!changed)
			break;
	}
}

static bool has_register_calls(void)
{
	const char *entry;
	const int *place;
	int i;

	for (i = 0; i < ncode; i++)
		if (code[i].kind == CALL && register_entry(code[i].sym, &entry, &place))
			return true;
	return false;
}

static bool optimize(const struct function *f)
{
	int round;
	bool shared = false;

	if (!ends_block(&code[ncode - 1]))
		return false;
	if ((f && f->used) || has_register_calls()) {
		settle();
		if (f && f->used)
			take_arguments(f->words, f->place);
		pass_arguments();
	}
	for (round = 0; round < 20; round++) {
		bool changed = false;

		changed |= clean_jumps();
		changed |= order_blocks();
		changed |= improve_values();
		changed |= join_moves();
		changed |= test_bits();
		changed |= remove_dead();
		changed |= join_stack();
		changed |= delay_pushes();
		changed |= drop_saves();
		changed |= improve_slots();
		if (changed)
			continue;
		if (shared || !share_addresses())
			break;
		shared = true;
	}
	frame_dropped = false;
	if (drop_frame_pointer()) {
		/* copies from and to R7 */
		for (round = 0; round < 5; round++) {
			bool step = improve_values();

			step |= join_moves();
			step |= remove_dead();
			if (!step)
				break;
		}
		clean_jumps();
	}
	use_negatives();
	join_words();
	choose_constants();
	index_labels();
	place_constants();
	return true;
}

static void write_lines(int from, int to)
{
	for (; from < to; from++)
		printf("%s\n", lines[from]);
}

/* The lines of the function that starts with .thumb_func in this line: from
 * *body to *end - 1. The label before the body goes to name. False if it is not
 * from mcg. */
static bool find_function_lines(int start, int *first, int *last, char name[256])
{
	int body = start + 1, end;
	bool mine = false;

	*name = 0;

	while (body < nlines && is_label(lines[body], name, 256)
	       && !isdigit((unsigned char)name[0]) && name[0] != '.')
		body++;
	/* a private function has a name with a dot, but one comes in any case */
	if (body == start + 1 && body < nlines && is_label(lines[body], name, 256))
		body++;
	locals_size = spills_size = saved_size = 0;
	for (end = body; end < nlines; end++) {
		struct words w;

		if (sscanf(lines[end], "! locals_size = %d", &locals_size) == 1)
			mine = true;
		sscanf(lines[end], "! spills_size = %d", &spills_size);
		sscanf(lines[end], "! saved_size = %d", &saved_size);
		if (split(lines[end], &w) && w.n > 0
		    && (strcmp(w.word[0], ".sect") == 0
			|| strcmp(w.word[0], ".thumb_func") == 0))
			break;
	}
	/* the last label can be one of the body */
	if (body != start + 2 || !is_label(lines[start + 1], name, 256))
		*name = 0;
	*first = body;
	*last = end;
	return mine;
}

/* Calls in lines that stay as they are. */
static void calls_as_text(int from, int to)
{
	for (; from < to; from++) {
		struct words w;
		struct function *f;

		if (split(lines[from], &w) && w.n == 2 && w.word[0][0] == 'b'
		    && (f = find_function(w.word[1])) != NULL)
			f->stack = true;
	}
}

/* Which functions can have their arguments in registers, and which calls can
 * use that? */
static void find_arguments(void)
{
	int n, i, end, body;
	char name[256];

	for (n = 0; n < nlines; n = end) {
		struct words w;
		struct function f = { 0 };

		end = n + 1;
		if (!split(lines[n], &w) || w.n != 1 || strcmp(w.word[0], ".thumb_func") != 0)
			continue;
		if (!find_function_lines(n, &body, &end, name) || name[0] != '_'
		    || !read_function(body, end) || !ends_block(&code[ncode - 1]))
			continue;
		settle();
		f.words = argument_words(f.place);
		if (!f.words || find_function(name))
			continue;
		f.name = copy(name, strlen(name));
		f.entry = more(NULL, strlen(name) + 3);
		sprintf((char *)f.entry, ".r%s", name);
		f.stack = is_mentioned(name);
		functions = more(functions, (nfunctions + 1) * sizeof *functions);
		functions[nfunctions++] = f;
	}
	if (!nfunctions)
		return;
	for (n = 0; n < nlines; n = end) {
		struct words w;

		end = n + 1;
		if (!split(lines[n], &w) || w.n != 1 || strcmp(w.word[0], ".thumb_func") != 0) {
			calls_as_text(n, end);
			continue;
		}
		if (!find_function_lines(n, &body, &end, name)
		    || !read_function(body, end) || !ends_block(&code[ncode - 1])) {
			calls_as_text(n, end);
			continue;
		}
		settle();
		stack_depth();
		for (i = 0; i < ncode; i++) {
			struct function *f;

			if (code[i].kind != CALL || !(f = find_function(code[i].sym)))
				continue;
			if (call_drops(i, f->words) && code[i].sp != UNKNOWN_SP)
				f->used = true;
			else
				f->stack = true;
		}
	}
}

/* Both entries of a function, or one. */
static void write_entries(const struct function *f)
{
	int i;

	if (f->stack) {
		printf("%s:\n", f->name);
		for (i = 0; i < f->words; i++)
			printf(i ? "ldr %s, [sp, #%d]\n" : "ldr %s, [sp]\n", regnames[f->place[i]], 4 * i);
	}
	printf("%s:\n", f->entry);
}

/* The function that starts with .thumb_func in this line; gives the line
 * after it. */
static int function(int start)
{
	char name[256];
	int body, end, n;
	struct function *f;

	if (!find_function_lines(start, &body, &end, name) || !read_function(body, end)
	    || (f = find_function(name), !optimize(f))) {
		write_lines(start, end);
		return end;
	}
	if (f && f->used) {
		write_lines(start, start + 1);
		write_entries(f);
	} else
		write_lines(start, body);
	for (n = 0; n < ncode; n++)
		write_insn(&code[n]);
	return end;
}

static void read_input(FILE *f)
{
	char *text = NULL, *s;
	size_t length = 0, size = 0, n;
	int room = 0;

	do {
		size += 65536;
		text = more(text, size + 1);
		n = fread(text + length, 1, size - length, f);
		length += n;
	} while (n > 0);
	text[length] = 0;
	for (s = text; *s; ) {
		size_t len = strcspn(s, "\n");
		bool last = !s[len];

		if (nlines == room) {
			room = room ? 2 * room : 1024;
			lines = more(lines, room * sizeof *lines);
		}
		s[len] = 0;
		lines[nlines++] = s;
		s += len + !last;
	}
}

/* Names in data, in constants and in directives. */
static void find_mentioned(void)
{
	int n;

	for (n = 0; n < nlines; n++) {
		const char *s = lines[n], *e;

		while (isspace((unsigned char)*s))
			s++;
		if (*s == '!' || !*s)
			continue;
		if (*s == '.' && !is_label(s, (char[256]){0}, 256)) {
			if (strncmp(s, ".ascii", 6) != 0)
				mention(s);
		} else if ((e = strchr(s, '=')) != NULL)
			mention(isalpha((unsigned char)*s) ? e : s);
	}
	if (nmentioned)
		qsort(mentioned, nmentioned, sizeof *mentioned, compare_names);
}

int main(int argc, char **argv)
{
	int n;

	if (argc > 1) {
		fprintf(stderr, "usage: %s < input > output\n", argv[0]);
		return 1;
	}
	read_input(stdin);
	find_mentioned();
	find_arguments();
	for (n = 0; n < nlines; ) {
		struct words w;

		if (split(lines[n], &w) && w.n == 1 && strcmp(w.word[0], ".thumb_func") == 0)
			n = function(n);
		else
			printf("%s\n", lines[n++]);
	}
	return ferror(stdin) || fflush(stdout) != 0 || ferror(stdout);
}
