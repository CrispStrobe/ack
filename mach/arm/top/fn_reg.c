/* ARM register lifetime, copy elimination, load reuse, and stack peepholes. */
#include "fn_internal.h"

/* The value that line i puts in register r is only used in the same block.
 * Return the last line that uses it, or -1. */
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

		if (armfn_computes(l) && (l->kind == ALU || !armfn_marked) && !(l->live & l->defs)) {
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

/* The operand of a load or store of one word is a label with an offset. */
bool armfn_named(const struct line *l, char *name, long long *offset)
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
	if (armfn_named(l, w->name, &w->offset)) {
		w->base = -1;
		return true;
	}
	w->base = l->reg[1];
	if (armfn_word(l, l->kind, &w->offset))
		return w->base != SP;
	/* only the frame */
	w->bytes = armfn_part(l, &w->offset);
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
bool armfn_free_since(int at, int i, int r)
{
	int k;

	for (k = at - 1; k < i; k++)
		if (k < 0 || (armfn_line[k].live & BIT(r)) || (k >= at && (armfn_line[k].defs & BIT(r))))
			return false;
	return true;
}

/* A value of the memory that is still in a register is not loaded again. The
 * code generator marks a volatile variable, but only once in v += 1: a function
 * with a mark stays as it is.
 *
 * If something else is in the register by now, a copy is made before that,
 * provided that the register of the load is free since then. */
void armfn_reuse_loads(void)
{
	enum { MAXKNOWN = 32 };
	static struct known known[MAXKNOWN], w;
	int i, k, m, n = 0, start = 0;
	char s[2 * MAXTEXT];

	if (armfn_marked)
		return;
	armfn_analyze();
	for (i = 0; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i];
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
				    && (known[m].lost == 0 || armfn_free_since(known[m].lost, i, w.reg))
				    && (k < 0 || known[k].lost != 0))
					k = m;
			if (k >= 0 && known[k].lost == 0 && known[k].reg == w.reg) {
				armfn_erase(i--);
				armfn_analyze();
				continue;
			}
			if (k >= 0) {
				sprintf(s, "MOV R%d,R%d", w.reg, known[k].reg);
				if (known[k].lost != 0) {
					armfn_erase(i);
					armfn_insert(known[k].lost, s);
					armfn_analyze();
					/* the copy changes what is known: do this block again */
					i = start - 1;
					n = 0;
					continue;
				}
				armfn_set(l, s);
				armfn_analyze();	/* the register is used longer now */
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
		if (armfn_is(l, "MOV", 2) && strlen(l->text) == 7 && l->reg[0] < SP
		    && l->reg[0] != l->reg[1])
			for (k = n - 1; k >= 0 && n < MAXKNOWN; k--)
				if (known[k].base == l->reg[1]) {
					known[n] = known[k];
					known[n++].base = l->reg[0];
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
/* xMULL Rl,Rh,Rp,Rq ... ADD.S Rd,Rx,Rl : ADC Re,Ry,Rh, where i is the ADD.S:
 *	xMLAL Rx,Ry,Rp,Rq : MOV Rd,Rx : MOV Re,Ry
 * Most of the time the copies go later. */
static bool accumulate(int i)
{
	struct line *b = &armfn_line[i], *c = &armfn_line[i + 1], *m = 0;
	int low, high, x, y, d, e, k, p, q;
	unsigned used = 0, changed = 0, after;
	char s[2 * MAXTEXT];
	char sign;

	if (!armfn_is(b, "ADD.S", 3) || strlen(b->text) != 11
	    || !armfn_is(c, "ADC", 3) || strlen(c->text) != 9 || c->live & FLAGS)
		return false;
	for (k = i - 1; k >= 0 && !armfn_ends_block(&armfn_line[k]); k--) {
		m = &armfn_line[k];
		if ((armfn_is(m, "SMULL", 4) || armfn_is(m, "UMULL", 4))
		    && (m->reg[0] == b->reg[1] || m->reg[0] == b->reg[2])
		    && (m->reg[1] == c->reg[1] || m->reg[1] == c->reg[2]))
			break;
		used |= m->uses;
		changed |= m->defs;
	}
	if (k < 0 || armfn_ends_block(&armfn_line[k]))
		return false;
	low = m->reg[0];
	high = m->reg[1];
	p = m->reg[2];
	q = m->reg[3];
	sign = m->text[0];
	d = b->reg[0];
	e = c->reg[0];
	x = b->reg[1] == low ? b->reg[2] : b->reg[1];
	y = c->reg[1] == high ? c->reg[2] : c->reg[1];
	if ((used | changed) & (BIT(low) | BIT(high)) || changed & (BIT(p) | BIT(q)))
		return false;
	/* four values, and the ADD.S does not change one that the ADC uses */
	if (x == low || x == high || y == low || y == high || x == y
	    || d == y || d == high || d == e)
		return false;
	/* what the new instructions leave in other registers */
	after = c->live & ~(BIT(d) | BIT(e));
	if (after & (BIT(low) | BIT(high) | BIT(x) | BIT(y)))
		return false;
	if (x >= SP || y >= SP || d >= SP || e >= SP)
		return false;
	if (x == q || y == q) {
		k = p;
		p = q;
		q = k;
		k = m - armfn_line;
		if (x == q || y == q)
			return false;
	}
	sprintf(s, "%cMLAL R%d,R%d,R%d,R%d", sign, x, y, p, q);
	armfn_set(b, s);
	sprintf(s, "MOV R%d,R%d", d, x);
	armfn_set(c, s);
	sprintf(s, "MOV R%d,R%d", e, y);
	armfn_insert(i + 2, s);
	if (e == y)
		armfn_erase(i + 2);
	if (d == x)
		armfn_erase(i + 1);
	armfn_erase(k);
	armfn_analyze();
	return true;
}

void armfn_combine(void)
{
	char s[2 * MAXTEXT];
	int i;
	long long n, m;

	for (i = 0; i + 1 < armfn_nlines; i++) {
		struct line *a = &armfn_line[i], *b = &armfn_line[i + 1], *c = &armfn_line[i + 2];
		int t = a->nregs ? a->reg[0] : -1;

		if (accumulate(i)) {
			i--;
			continue;
		}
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

/* Several pushes as one */

#define PUSHED	(SCRATCH | BIT(11))	/* registers to choose from */

/* The value that line i puts in r, up to line end. Return its last use, or -1
 * if it is used after line end or changed on the way. */
static int used_until(int i, int end, int r)
{
	int k, last = i;

	for (k = i + 1; k <= end; k++) {
		const struct line *l = &armfn_line[k];

		if (l->uses & BIT(r)) {
			last = k;
			if ((l->kind == LOAD || l->kind == STORE) && strstr(l->text, "],") != 0
			    && l->reg[1] == r)
				return -1;
		}
		if (l->defs & BIT(r))
			return l->conditional ? -1 : last;
	}
	return armfn_line[end].live & BIT(r) ? -1 : last;
}

/* Put the value of line i that is in register from in another one: the highest
 * below limit that is free and not one of others. Return it, or -1. */
static int move_value(int i, int end, int from, int limit, unsigned others)
{
	int last, r;

	if (!armfn_computes(&armfn_line[i]) || armfn_line[i].reg[0] != from
	    || !(BIT(from) & PUSHED) || (last = used_until(i, end, from)) <= i)
		return -1;
	for (r = limit - 1; r >= 0; r--) {
		if (!(BIT(r) & PUSHED) || BIT(r) & others || r == from || !is_free(i, last, r))
			continue;
		if (!armfn_rename_value(i, last, from, r)) {
			/* r was not used, so this is the way back */
			armfn_rename_value(i, last, r, from);
			continue;
		}
		armfn_analyze();
		return r;
	}
	return -1;
}

/* The line before end in this block that gives r its value, or -1 */
static int giver(int end, int r)
{
	int k;

	for (k = end - 1; k >= 0 && !armfn_ends_block(&armfn_line[k]); k--)
		if (armfn_line[k].defs & BIT(r))
			return k;
	return -1;
}

/* The registers of a push, from the lowest */
static int pushed_words(const struct line *l, int *word)
{
	int k, n = 0;
	unsigned mask = 0;

	for (k = 1; k < l->nregs; k++)
		mask |= BIT(l->reg[k]);
	for (k = 0; k < 16; k++)
		if (mask & BIT(k))
			word[n++] = k;
	return n;
}

/* Make one push of those in line a and line b. The last word that is pushed
 * must have the lowest register. */
static bool join_two(int a, int b, bool raise)
{
	int first[16], second[16], n, m, j, k, limit;
	unsigned high = 0, low;
	char s[2 * MAXTEXT];

	n = pushed_words(&armfn_line[a], first);
	m = pushed_words(&armfn_line[b], second);
	if (n == 0 || m == 0 || first[n - 1] >= SP || second[m - 1] >= SP)
		return false;
	if (raise) {
		limit = SP;
		for (j = n - 1; j >= 0; j--) {
			unsigned busy = 0;
			int r;

			/* it has to stay there until line b */
			for (k = a; k < b; k++)
				busy |= armfn_line[k].live;
			for (k = a + 1; k <= b; k++)
				busy |= armfn_line[k].uses | armfn_line[k].defs;
			k = giver(a, first[j]);
			r = k < 0 ? -1 : move_value(k, a, first[j], limit, busy);
			if (r > first[j])
				first[j] = r;
			else if (r >= 0)
				return false;
			limit = first[j];
		}
	}
	for (j = 0; j < n; j++)
		high |= BIT(first[j]);
	/* nothing may change the words of the first push before the second */
	for (k = a + 1; k < b; k++) {
		int r;

		while (armfn_line[k].defs & high) {
			for (r = 0; !(armfn_line[k].defs & high & BIT(r)); r++)
				;
			low = 0;
			for (j = 0; j < m; j++)
				low |= BIT(second[j]);
			j = move_value(k, b, r, first[0], high | low);
			if (j < 0)
				return false;
			/* was it the value that is pushed? */
			if (giver(b, j) == k && low & BIT(r)) {
				int w;

				for (w = 0; second[w] != r; w++)
					;
				for (low = 0, r = 1; r < armfn_line[b].nregs; r++)
					low |= BIT(armfn_line[b].reg[r]);
				if (low & BIT(j))
					second[w] = j;
			}
		}
	}
	limit = first[0];
	for (j = m - 1; j >= 0; j--) {
		if (second[j] >= limit) {
			unsigned others = high;

			for (k = 0; k < m; k++)
				others |= BIT(second[k]);
			k = giver(b, second[j]);
			k = k < 0 ? -1 : move_value(k, b, second[j], limit, others);
			if (k < 0)
				return false;
			second[j] = k;
		}
		limit = second[j];
	}
	low = 0;
	for (j = 0; j < m; j++)
		low |= BIT(second[j]);
	/* once more, as this must be right */
	{
		unsigned now = 0;

		for (k = 1; k < armfn_line[b].nregs; k++)
			now |= BIT(armfn_line[b].reg[k]);
		if (now != low || low >= (high & -high))
			return false;
		now = 0;
		for (k = 1; k < armfn_line[a].nregs; k++)
			now |= BIT(armfn_line[a].reg[k]);
		if (now != high)
			return false;
		for (k = a + 1; k < b; k++)
			if (armfn_line[k].defs & high)
				return false;
	}
	strcpy(s, "STMFD R12<,{");
	armfn_list(s + strlen(s), high | low);
	armfn_set(&armfn_line[b], s);
	armfn_erase(a);
	return true;
}

/* MOV R8,#2 : STMFD R12<,{R8} : MOV R8,#1 : STMFD R12<,{R8} and the like: with
 * other registers one push is enough. */
void armfn_join_pushes(void)
{
	int a, b, start, way;

	armfn_analyze();
	for (b = 1; b < armfn_nlines; b++) {
		if (armfn_line[b].kind != PUSH)
			continue;
		/* a call through a pointer needs its push */
		if (b + 1 < armfn_nlines && armfn_line[b + 1].kind == CALL
		    && strcmp(armfn_line[b + 1].target, ".cai") == 0)
			continue;
		for (a = b - 1; a >= 0 && armfn_line[a].kind != PUSH
		    && !armfn_ends_block(&armfn_line[a])
		    && !((armfn_line[a].uses | armfn_line[a].defs) & BIT(SP)); a--)
			;
		if (a < 0 || armfn_line[a].kind != PUSH)
			continue;
		for (start = a; start > 0 && !armfn_ends_block(&armfn_line[start - 1]); start--)
			;
		for (way = 0; way < 2; way++) {
			struct line *before;
			size_t size = (b - start + 1) * sizeof *before;

			before = malloc(size);
			if (before == 0) {
				fprintf(stderr, "out of memory\n");
				exit(1);
			}
			memcpy(before, armfn_line + start, size);
			if (join_two(a, b, way != 0)) {
				free(before);
				armfn_analyze();
				b = a - 1;	/* now it is before the old line b */
				if (b < 0)
					b = 0;
				break;
			}
			memcpy(armfn_line + start, before, size);
			free(before);
			armfn_analyze();
		}
	}
}
