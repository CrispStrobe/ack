/* ARM register lifetime, copy elimination, load reuse, and stack peepholes. */
#include "fn_internal.h"

int armfn_last_use(int i, int r)
{
	int k, last = i;

	for (k = i + 1; k < armfn_nlines; k++) {
		struct line *l = &armfn_line[k];

		if (armfn_ends_block(l))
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
bool armfn_rename_value(int i, int last, int from, int to)
{
	int k, j;
	bool good = true;
	struct line *l;

	armfn_line[i].reg[armfn_line[i].kind == POP ? 1 : 0] = to;
	good = armfn_legal(&armfn_line[i]);
	for (k = i + 1; k <= last; k++) {
		l = &armfn_line[k];
		for (j = 0; j < l->nregs; j++)
			if (l->reg[j] == from && (!l->def[j] || l->conditional))
				l->reg[j] = to + 32;
		for (j = 0; j < l->nregs; j++)
			if (l->reg[j] >= 32)
				l->reg[j] -= 32;
		if (!armfn_legal(l))
			good = false;
	}
	for (k = i; k <= last; k++)
		armfn_masks(&armfn_line[k]);
	return good;
}

/* A conditional instruction changes the value of line i in register r. */
bool armfn_modified(int i, int last, int r)
{
	int k;

	for (k = i + 1; k <= last; k++)
		if (armfn_line[k].conditional && (armfn_line[k].defs & BIT(r)))
			return true;
	return false;
}

static struct line *copy;
static int copies;

void armfn_save(int from, int to)
{
	if (copies < to - from + 1) {
		copies = to - from + 1;
		copy = realloc(copy, copies * sizeof *copy);
		if (copy == 0) {
			fprintf(stderr, "out of memory\n");
			exit(1);
		}
	}
	memcpy(copy, armfn_line + from, (to - from + 1) * sizeof *copy);
}

void armfn_restore(int from, int to)
{
	memcpy(armfn_line + from, copy, (to - from + 1) * sizeof *copy);
}

/* Register to is not used from after line i up to line last, whose result may
 * be put there. */
static bool is_free(int i, int last, int to)
{
	int k;

	for (k = i; k <= last; k++) {
		if (k < last && (armfn_line[k].live & BIT(to)))
			return false;
		if (k > i && (armfn_line[k].uses & BIT(to)))
			return false;
		if (k > i && k < last && (armfn_line[k].defs & BIT(to)))
			return false;
	}
	return true;
}

/* A line that only computes one register */
bool armfn_computes(const struct line *l)
{
	return (l->kind == ALU || (l->kind == LOAD && strstr(l->text, "],") == 0))
	    && !l->conditional && l->reg[0] < SP && l->defs == BIT(l->reg[0]);
}

/* A line that computes register r, or takes it from the stack */
static bool gives(const struct line *l, int r)
{
	return l->kind == POP ? l->nregs == 2 && l->reg[1] == r
	    : armfn_computes(l) && l->reg[0] == r;
}

/* MOV.c Rs,#a ; MOV.d Rs,#b, where d is the opposite of c */
static bool either_constant(int i, int r)
{
	char c[3] = "";
	int k;

	for (k = i; k < i + 2; k++)
		if (strncmp(armfn_line[k].text, "MOV.", 4) != 0 || armfn_line[k].nregs != 1
		    || armfn_line[k].reg[0] != r || armfn_line[k].text[6] != ' '
		    || strncmp(armfn_line[k].text + 8, ",#", 2) != 0)
			return false;
	memcpy(c, armfn_line[i].text + 4, 2);
	k = armfn_find(c, armfn_conditions);
	return k >= 0 && strncmp(armfn_line[i + 1].text + 4, armfn_inverse[k], 2) == 0;
}

/* Copies between registers */
bool armfn_remove_copies(void)
{
	bool changed = false;
	int i, k, last;

	for (i = 0; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];
		int d, s;

		if (armfn_computes(l) && l->kind == ALU && !(l->live & l->defs)) {
			armfn_erase(i--);
			armfn_analyze();
			changed = true;
			continue;
		}
		if (!armfn_is(l, "MOV", 2) || strlen(l->text) != 7)
			continue;
		d = l->reg[0];
		s = l->reg[1];
		if (d >= FP || s >= FP || d == SP || s == SP)
			continue;
		if (d == s) {
			armfn_erase(i--);
			armfn_analyze();
			changed = true;
			continue;
		}
		if (i >= 2 && !(l->live & BIT(s)) && either_constant(i - 2, s)) {
			for (k = i - 2; k < i; k++) {
				armfn_line[k].reg[0] = d;
				armfn_masks(&armfn_line[k]);
			}
			armfn_erase(i--);
			armfn_analyze();
			changed = true;
			continue;
		}
		/* s was computed in this block, and is not used after it: compute it
		 * in d */
		for (k = i - 1; k >= 0 && !armfn_ends_block(&armfn_line[k]); k--)
			if ((armfn_line[k].defs | armfn_line[k].uses) & BIT(d)
			    || armfn_line[k].defs & BIT(s))
				break;
		if (k >= 0 && !armfn_ends_block(&armfn_line[k]) && gives(&armfn_line[k], s)
		    && !(armfn_line[k].defs & BIT(d)) && (last = armfn_last_use(k, s)) >= i
		    && !armfn_modified(k, last, s)) {
			int j;

			for (j = i + 1; j <= last; j++)
				if (armfn_line[j].defs & BIT(d))
					break;
			if (j > last) {
				armfn_save(k, last);
				if (armfn_rename_value(k, last, s, d)) {
					armfn_erase(i--);
					armfn_analyze();
					changed = true;
					continue;
				}
				armfn_restore(k, last);
			}
		}
		/* use s where d is used */
		last = armfn_last_use(i, d);
		if (last > i && !armfn_modified(i, last, d)) {
			for (k = i + 1; k < last; k++)
				if (armfn_line[k].defs & BIT(s))
					break;
			if (k == last) {
				armfn_save(i, last);
				if (armfn_rename_value(i, last, d, s)) {
					armfn_erase(i--);
					armfn_analyze();
					changed = true;
					continue;
				}
				armfn_restore(i, last);
			}
		}
	}
	return changed;
}

/* [Rn] or [Rn,#n] of a whole word */
bool armfn_word(const struct line *l, enum kind kind, long long *offset)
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
int armfn_part(const struct line *l, long long *offset)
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

/* A value of the frame that is still in a register is not loaded again. Only
 * the frame: another word can change without a store in this function. */
void armfn_reuse_loads(void)
{
	enum { MAXKNOWN = 24 };
	struct { long long offset; int reg, bytes; char op[6]; } known[MAXKNOWN];
	int i, k, n = 0;
	long long offset;
	char s[2 * MAXTEXT];

	for (i = 0; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];
		int bytes;

		if (l->kind == LABEL || l->kind == CALL || l->kind == RETURN
		    || (l->kind == BRANCH && !l->conditional)) {
			n = 0;
			continue;
		}
		bytes = armfn_word(l, l->kind, &offset) && l->reg[1] == FP
		    && l->reg[0] < SP ? 4 : armfn_part(l, &offset);
		if (l->kind == LOAD && bytes != 0) {
			for (k = 0; k < n; k++)
				if (known[k].offset == offset && known[k].bytes == bytes
				    && (bytes == 4 || strncmp(l->text, known[k].op, 5) == 0))
					break;
			if (k < n) {
				if (known[k].reg == l->reg[0]) {
					armfn_erase(i--);
					continue;
				}
				sprintf(s, "MOV R%d,R%d", l->reg[0], known[k].reg);
				if (bytes < 4) {
					/* the copy does not say that it is a part */
					armfn_set(l, s);
					for (k = 0; k < n; k++)
						if (l->defs & BIT(known[k].reg))
							known[k--] = known[--n];
					continue;
				}
				armfn_set(l, s);
			}
		} else if (l->kind == STORE) {
			for (k = 0; k < n; k++)
				if (bytes == 0 || (known[k].offset + known[k].bytes > offset
					&& known[k].offset < offset + bytes))
					known[k--] = known[--n];
		}
		for (k = 0; k < n; k++)
			if (l->defs & BIT(known[k].reg))
				known[k--] = known[--n];
		/* A register can have more bits than the part that is stored. */
		if (n < MAXKNOWN && (bytes == 4 || (bytes != 0 && l->kind == LOAD))
		    && (l->kind == STORE || l->kind == LOAD || l->kind == ALU)) {
			known[n].offset = offset;
			known[n].bytes = bytes;
			memcpy(known[n].op, l->text, 5);
			known[n++].reg = l->reg[0];
		}
	}
	armfn_analyze();
}

/* A push and a pop in the same block that only copy a register */
void armfn_push_and_pop(void)
{
	int i, k, a, b;
	unsigned defs, uses;
	char s[2 * MAXTEXT];

	for (i = 0; i < armfn_nlines; i++) {
		if (armfn_line[i].kind != PUSH || armfn_line[i].nregs != 2 || armfn_line[i].reg[1] >= SP)
			continue;
		a = armfn_line[i].reg[1];
		defs = uses = 0;
		for (k = i + 1; k < armfn_nlines && !armfn_ends_block(&armfn_line[k])
		    && !((armfn_line[k].defs | armfn_line[k].uses) & BIT(SP)); k++) {
			defs |= armfn_line[k].defs;
			uses |= armfn_line[k].uses;
		}
		if (k >= armfn_nlines || armfn_line[k].kind != POP || armfn_line[k].nregs != 2)
			continue;
		b = armfn_line[k].reg[1];
		if (b >= SP)
			continue;
		sprintf(s, "MOV R%d,R%d", b, a);
		if (!(defs & BIT(a))) {
			armfn_set(&armfn_line[k], s);
			armfn_erase(i);
		} else if (!((defs | uses) & BIT(b))) {
			/* b has no other value that is used from here */
			armfn_set(&armfn_line[i], s);
			armfn_erase(k);
		} else
			continue;
		armfn_analyze();
	}
}

/* LDMFD R12<,{Ra} : LDMFD R12<,{Rb} in lines i and i + 1, where a > b: use
 * another register for one of the values. */
static bool order_pops(int i)
{
	int a = armfn_line[i].reg[1], b = armfn_line[i + 1].reg[1], r, last;

	last = armfn_last_use(i, a);
	if (last > i && !armfn_modified(i, last, a))
		for (r = b - 1; r >= 0; r--)
			if ((BIT(r) & SCRATCH) && is_free(i, last, r)) {
				armfn_save(i, last);
				if (armfn_rename_value(i, last, a, r))
					return true;
				armfn_restore(i, last);
			}
	last = armfn_last_use(i + 1, b);
	if (last > i + 1 && !armfn_modified(i + 1, last, b))
		for (r = a + 1; r <= 11; r++)
			if ((BIT(r) & (SCRATCH | BIT(11))) && is_free(i + 1, last, r)) {
				armfn_save(i + 1, last);
				if (armfn_rename_value(i + 1, last, b, r))
					return true;
				armfn_restore(i + 1, last);
			}
	return false;
}

/* Two or three instructions for which there is a shorter form */
void armfn_combine(void)
{
	char s[2 * MAXTEXT];
	int i;
	long long n, m;

	for (i = 0; i + 1 < armfn_nlines; i++) {
		struct line *a = &armfn_line[i], *b = &armfn_line[i + 1], *c = &armfn_line[i + 2];
		int t = a->nregs ? a->reg[0] : -1;

		/* MOV Rt,#n : RSB Rd,Rt,#0 */
		if (armfn_is(a, "MOV", 1) && armfn_is(b, "RSB", 2) && b->reg[1] == t
		    && (b->reg[0] == t || !(b->live & BIT(t))) && b->reg[0] < SP
		    && armfn_number(a, &n) && armfn_number(b, &m) && m == 0 && n > 0) {
			sprintf(s, "MOV R%d,#%lld", b->reg[0], -n);
			armfn_set(a, s);
			armfn_erase(i + 1);
			i--;	/* a CMP can follow */
			armfn_analyze();
			continue;
		}
		/* MOV Rt,#-n : CMP Rx,Rt. The assembler makes it CMN. */
		if (armfn_is(a, "MOV", 1) && armfn_number(a, &n) && n < 0 && n >= -255
		    && armfn_is(b, "CMP", 2) && strlen(b->text) == 7 && b->reg[1] == t
		    && b->reg[0] != t && !(b->live & BIT(t))) {
			sprintf(s, "CMP R%d,#%lld", b->reg[0], n);
			armfn_set(a, s);
			armfn_erase(i + 1);
			armfn_analyze();
			continue;
		}
		/* LDR.B Rt,X : AND Rd,Rt,#255 */
		if (a->kind == LOAD && !a->conditional && strncmp(a->text, "LDR.B ", 6) == 0
		    && armfn_is(b, "AND", 2) && b->reg[1] == t && b->reg[0] < SP
		    && armfn_number(b, &n) && n == 255) {
			sprintf(s, "MOV R%d,R%d", b->reg[0], t);
			armfn_set(b, s);
			armfn_analyze();
			continue;
		}
		/* LDMFD R12<,{Ra} : LDMFD R12<,{Rb} */
		if (a->kind == POP && b->kind == POP && a->nregs == 2 && b->nregs == 2
		    && a->reg[1] < SP && b->reg[1] < SP
		    && (a->reg[1] < b->reg[1] || (a->reg[1] > b->reg[1] && order_pops(i)))) {
			sprintf(s, "LDMFD R12<,{R%d,R%d}", a->reg[1], b->reg[1]);
			armfn_set(a, s);
			armfn_erase(i + 1);
			armfn_analyze();
			continue;
		}
		/* MUL Rt,Rx,Ry : ADD Rd,Rn,Rt */
		if (armfn_is(a, "MUL", 3) && armfn_is(b, "ADD", 3) && strlen(b->text) == 9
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
				armfn_set(a, s);
				armfn_erase(i + 1);
				armfn_analyze();
				continue;
			}
		}
		/* sign extension of a byte before a comparison with 0 */
		if (i + 3 < armfn_nlines && armfn_is(a, "MOV", 2) && armfn_is(b, "MOV", 2) && armfn_is(c, "CMP", 1)
		    && strcmp(a->text + 7, ",LSL#24") == 0
		    && strcmp(b->text + 7, ",ASR#24") == 0
		    && b->reg[0] == t && b->reg[1] == t && c->reg[0] == t
		    && armfn_number(c, &n) && n == 0 && !(c->live & BIT(t))
		    && armfn_line[i + 3].kind == BRANCH && !(armfn_line[i + 3].live & FLAGS)
		    && (strncmp(armfn_line[i + 3].text, "BEQ ", 4) == 0
			|| strncmp(armfn_line[i + 3].text, "BNE ", 4) == 0)) {
			sprintf(s, "TST R%d,#255", a->reg[1]);
			armfn_set(a, s);
			armfn_erase(i + 2);
			armfn_erase(i + 1);
			armfn_analyze();
		}
	}
}

/* Use few registers for the values inside a block, to have some for loops. */
void armfn_pack(void)
{
	static const int order[] = { 8, 3, 2, 1, 0 };
	int i, k, r, last;

	for (i = 0; i < armfn_nlines; i++) {
		if (!armfn_computes(&armfn_line[i]) && !(armfn_line[i].kind == LOAD && !armfn_line[i].conditional))
			continue;
		r = armfn_line[i].reg[0];
		if (!(BIT(r) & SCRATCH) || (last = armfn_last_use(i, r)) <= i)
			continue;
		for (k = 0; order[k] != r; k++)
			if (is_free(i, last, order[k])) {
				armfn_save(i, last);
				if (armfn_rename_value(i, last, r, order[k])) {
					armfn_analyze();
					break;
				}
				armfn_restore(i, last);
			}
	}
}

/* Loops */

