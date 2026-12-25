/* Steps, counts and comparisons that are left when the loops have their final
 * form, values that are loaded again, and values on the stack that fit in a
 * free register. */
#include "fn_internal.h"

/* The function is complete. */
/* RSB Rt,Ra,#0 : ADD Rd,Rt,Rb is SUB Rd,Rb,Ra. */
void armfn_negations(void)
{
	int i, k, other;
	long long n;
	char s[MAXTEXT];

	for (i = 0; i < armfn_nlines; i++) {
		struct line *l = &armfn_line[i], *m;

		if (!armfn_is(l, "RSB", 2) || l->conditional || !armfn_number(l, &n) || n != 0
		    || l->reg[0] == l->reg[1])
			continue;
		k = armfn_last_use(i, l->reg[0]);
		if (k <= i || armfn_modified(i, k, l->reg[0]))
			continue;
		m = &armfn_line[k];
		if (!armfn_is(m, "ADD", 3) || m->conditional
		    || strcmp(m->text, "ADD \1,\2,\3") != 0
		    || m->reg[1] == m->reg[2])
			continue;
		other = m->reg[1] == l->reg[0] ? m->reg[2] : m->reg[1];
		if (other >= SP || m->reg[0] >= SP || l->reg[1] >= SP)
			continue;
		for (n = i + 1; n < k; n++)
			if ((armfn_line[n].uses & BIT(l->reg[0]))
			    || (armfn_line[n].defs & BIT(l->reg[1])))
				break;
		if (n < k)
			continue;
		sprintf(s, "SUB R%d,R%d,R%d", m->reg[0], other, l->reg[1]);
		armfn_set(m, s);
		armfn_erase(i--);
		armfn_analyze();
	}
}

/* a[n++]: MOV Rt,Rn : ADD Rn,Rn,#k : .. Rt .. is .. Rn .. : ADD Rn,Rn,#k if
 * nothing else needs the new value before. */
void armfn_later_steps(void)
{
	int i, k, last, from, to;
	long long n;
	char s[2 * MAXTEXT];

	for (i = 0; i + 2 < armfn_nlines; i++) {
		if (!armfn_is(&armfn_line[i], "MOV", 2) || strcmp(armfn_line[i].text, "MOV \1,\2") != 0
		    || armfn_line[i].conditional || armfn_line[i].reg[0] >= SP || armfn_line[i].reg[1] >= SP
		    || !armfn_steps(&armfn_line[i + 1], &n) || armfn_line[i + 1].conditional
		    || (armfn_line[i + 1].defs & FLAGS)
		    || armfn_line[i + 1].reg[0] != armfn_line[i].reg[1])
			continue;
		from = armfn_line[i].reg[0];
		to = armfn_line[i].reg[1];
		if (from == to)
			continue;
		last = armfn_last_use(i, from);
		if (last <= i + 1 || armfn_modified(i, last, from) || armfn_ends_block(&armfn_line[last]))
			continue;
		for (k = i + 2; k <= last; k++)
			if ((armfn_line[k].uses | armfn_line[k].defs) & BIT(to))
				break;
		if (k <= last)
			continue;
		armfn_save(i, last);
		if (!armfn_rename_value(i, last, from, to)) {
			armfn_restore(i, last);
			continue;
		}
		armfn_print(&armfn_line[i + 1], s);
		armfn_insert(last + 1, s);
		armfn_erase(i + 1);
		armfn_erase(i);
		armfn_analyze();
		i--;
	}
}

/* while (n--): MOV Rt,Rn : SUB Rn,Rn,#1 : CMP Rt,#0 : BNE. The subtraction
 * has no borrow if n was not 0. */
void armfn_count_down(void)
{
	static const char *const from[] = { "NE", "EQ", "HI", "LS", "GT", "LE", 0 };
	static const char *const to[] = { "CS", "CC", "CS", "CC", "GE", "LT" };
	char condition[3], s[2 * MAXTEXT];
	int i, k, target;
	unsigned live;
	long long n;

	for (i = 0; i + 3 < armfn_nlines; i++) {
		struct line *move = &armfn_line[i], *step = &armfn_line[i + 1];
		struct line *b = &armfn_line[i + 3];

		if (!armfn_is(move, "MOV", 2) || strcmp(move->text, "MOV \1,\2") != 0
		    || move->conditional || move->reg[0] == move->reg[1]
		    || !armfn_is(step, "SUB", 2) || step->conditional
		    || step->reg[0] != move->reg[1] || step->reg[1] != move->reg[1]
		    || !armfn_number(step, &n) || n != 1
		    || !armfn_test_and_branch(i + 2, &n, condition) || n != 0
		    || armfn_line[i + 2].reg[0] != move->reg[0]
		    || (b->live & (FLAGS | BIT(move->reg[0])))
		    || (k = armfn_find(condition, from)) < 0)
			continue;
		armfn_print(b, s);
		memcpy(s + 1, to[k], 2);
		target = b->to;
		live = b->live;
		armfn_set(b, s);
		b->to = target;
		b->live = live;
		sprintf(s, "SUB.S R%d,R%d,#1", step->reg[0], step->reg[1]);
		armfn_set(step, s);
		armfn_erase(i + 2);
		armfn_erase(i);
		armfn_analyze();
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

	if (!armfn_number(&armfn_line[test], &m))
		return 0;
	for (count = 1; count < MANY; count++) {
		n += step;
		if (n > 0x7FFFFFFFL || !armfn_outcome(&armfn_line[test + 1], n, m, &taken))
			return 0;
		if (!taken)
			return count;
	}
	return 0;
}

/* A register that only counts how often a loop runs: MOV R,#a : L: .. :
 * ADD R,R,#b : .. : CMP R,#c : Bcc L. Count down to 0 with one instruction. */
void armfn_only_counts(void)
{
	int first, last, i, start, add, count;
	long long n, step;
	char s[2 * MAXTEXT];

	for (last = 2; last + 1 < armfn_nlines; last++) {
		unsigned r;

		if (armfn_line[last].kind != BRANCH || !armfn_line[last].conditional || armfn_line[last].table
		    || (first = armfn_line[last].to) >= last - 1 || (armfn_line[last].live & FLAGS)
		    || !armfn_is(&armfn_line[last - 1], "CMP", 1) || armfn_line[last - 1].conditional)
			continue;
		r = armfn_line[last - 1].reg[0];
		if (r >= SP || armfn_entry(first, last) != first)
			continue;
		add = -1;
		for (i = first; i <= last; i++) {
			const struct line *l = &armfn_line[i];

			if (l->kind == BRANCH && (l->to < first || l->to > last)
			    && (armfn_line[l->to].live & BIT(r)))
				break;
			if (i == last - 1 || !((l->defs | l->uses) & BIT(r)))
				continue;
			if (add >= 0 || !armfn_is(l, "ADD", 2) || l->conditional
			    || l->reg[0] != (int) r || l->reg[1] != (int) r
			    || !armfn_number(l, &step) || step <= 0)
				break;
			add = i;
		}
		if (i <= last || add < 0
		    || ((armfn_line[last + 1].uses | (armfn_line[last + 1].live & ~armfn_line[last + 1].defs))
		    & BIT(r)))
			continue;
		for (i = add + 1; i < last - 1; i++)
			if (armfn_line[i].kind == LABEL || armfn_line[i].kind == BRANCH
			    || armfn_line[i].kind == RETURN || armfn_line[i].table)
				break;
		if (i < last - 1 || (start = armfn_number_from(first, r, &n)) < 0)
			continue;
		for (i = start + 1; i < first; i++)
			if (armfn_line[i].uses & BIT(r))
				break;
		if (i < first || (count = turns(last - 1, n, step)) == 0 || armfn_size_of(count) > 4)
			continue;
		sprintf(s, "MOV R%d,#%d", r, count);
		armfn_set(&armfn_line[start], s);
		sprintf(s, "SUB.S R%d,R%d,#1", r, r);
		armfn_set(&armfn_line[last - 1], s);
		sprintf(s, "BNE %s", armfn_line[last].target);
		armfn_set(&armfn_line[last], s);
		armfn_erase(add);
		last--;
		armfn_analyze();
	}
}

/* LDRSB or LDRSH Rr whose only use is line test */
static int signed_load(int test, int r)
{
	int i, k;

	for (i = test - 1; i >= 0 && !armfn_ends_block(&armfn_line[i]); i--)
		if (armfn_line[i].defs & BIT(r))
			break;
	if (i < 0 || armfn_ends_block(&armfn_line[i]) || armfn_line[i].kind != LOAD || armfn_line[i].conditional
	    || armfn_line[i].reg[0] != r || (armfn_line[i].defs & ~BIT(r))
	    || (strncmp(armfn_line[i].text, "LDRSB ", 6) != 0
		&& strncmp(armfn_line[i].text, "LDRSH ", 6) != 0)
	    || armfn_last_use(i, r) != test)
		return -1;
	for (k = i + 1; k < test; k++)
		if (armfn_line[k].uses & BIT(r))
			return -1;
	return i;
}

/* Two bytes are equal with or without their signs. Without, more addresses are
 * possible, and the value may be in a register already. */
void armfn_equal_parts(void)
{
	int i, k, n, at[2], length[2];
	long long m;
	char s[2 * MAXTEXT];

	for (i = 1; i + 1 < armfn_nlines; i++) {
		const struct line *b = &armfn_line[i + 1];

		if (armfn_line[i].conditional || b->kind != BRANCH || !b->conditional || b->table
		    || (b->live & FLAGS) || (strncmp(b->text, "BEQ ", 4) != 0
			&& strncmp(b->text, "BNE ", 4) != 0))
			continue;
		if (armfn_is(&armfn_line[i], "CMP", 1) && armfn_number(&armfn_line[i], &m) && m >= 0 && m <= 127)
			n = 1;
		else if (armfn_is(&armfn_line[i], "CMP", 2) && strcmp(armfn_line[i].text, "CMP \1,\2") == 0
		    && armfn_line[i].reg[0] != armfn_line[i].reg[1])
			n = 2;
		else
			continue;
		for (k = 0; k < n; k++) {
			if ((at[k] = signed_load(i, armfn_line[i].reg[k])) < 0)
				break;
			length[k] = armfn_line[at[k]].text[4];
		}
		if (k < n || (n == 2 && length[0] != length[1]))
			continue;
		for (k = 0; k < n; k++) {
			char rest[2 * MAXTEXT];

			armfn_print(&armfn_line[at[k]], rest);
			sprintf(s, "%s%s", length[k] == 'B' ? "LDR.B" : "LDRH", rest + 5);
			armfn_set(&armfn_line[at[k]], s);
		}
		armfn_analyze();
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
	const struct line *l = &armfn_line[from];
	int k, r = l->reg[0];
	char s[MAXTEXT];

	for (k = at; k < armfn_nlines; k++) {
		struct line *m = &armfn_line[k];

		if (may_store(m) || m->kind == LABEL || m->kind == BRANCH)
			return false;
		if (m->kind == LOAD && !m->conditional && same_load(l, m)) {
			if (m->reg[0] == r)
				armfn_erase(k);
			else {
				sprintf(s, "MOV R%d,R%d", m->reg[0], r);
				armfn_set(m, s);
			}
			armfn_analyze();
			return true;
		}
		if (m->defs & l->defs || m->defs & l->uses)
			return false;
	}
	return false;
}

/* if (*p != 0 && *p != x): the second load is not necessary. */
void armfn_loaded_before_branch(void)
{
	int i, k, to;

	if (armfn_marked)
		return;
	for (i = 0; i < armfn_nlines; i++) {
		const struct line *l = &armfn_line[i];

		if (l->kind != LOAD || l->conditional || l->nregs < 2 || l->reg[0] >= SP
		    || l->defs != BIT(l->reg[0]) || (l->uses & BIT(l->reg[0])))
			continue;
		for (k = i + 1; k < armfn_nlines && armfn_line[k].kind != BRANCH && armfn_line[k].kind != LABEL
		    && !may_store(&armfn_line[k]) && !(armfn_line[k].defs & (l->defs | l->uses)); k++)
			;
		if (k + 1 >= armfn_nlines || armfn_line[k].kind != BRANCH || !armfn_line[k].conditional
		    || armfn_line[k].table)
			continue;
		if (load_again(i, k + 1)) {
			i--;
			continue;
		}
		to = armfn_line[k].to;
		if (to > 0 && armfn_references(to) == 1 && (armfn_line[to - 1].kind == RETURN
			|| (armfn_line[to - 1].kind == BRANCH && !armfn_line[to - 1].conditional)
			|| to - 1 == k)
		    && load_again(i, to + 1))
			i = -1;
	}
}

/* The same comparison again after a branch */
void armfn_same_tests(void)
{
	int i, k;

	for (i = 0; i + 2 < armfn_nlines; i++) {
		if (armfn_line[i].kind != COMPARE || armfn_line[i].conditional)
			continue;
		for (k = i + 1; k < armfn_nlines && armfn_line[k].kind == BRANCH
		    && armfn_line[k].conditional && !armfn_line[k].table; k++)
			;
		if (k > i + 1 && k < armfn_nlines && armfn_line[k].kind == COMPARE
		    && !armfn_line[k].conditional && armfn_same_line(&armfn_line[i], &armfn_line[k])) {
			armfn_erase(k);
			armfn_analyze();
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
	for (k = i + 1; k < armfn_nlines && k - i <= SPAN; k++) {
		const struct line *l = &armfn_line[k];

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
			if (!armfn_is(l, "ADD", 2) || l->reg[0] != SP || l->reg[1] != SP
			    || !armfn_number(l, &bytes) || bytes < 0 || bytes % 4 != 0
			    || bytes > 4 * d)
				return -1;
			d -= bytes / 4;
		}
		if (d < 0)
			return -1;
	}
	if (k >= armfn_nlines || k - i > SPAN)
		return -1;
	for (n = 0; n < armfn_nlines; n++)
		if ((n < i || n > k) && armfn_line[n].kind == BRANCH && armfn_line[n].to >= lowest
		    && armfn_line[n].to <= k)
			return -1;
	return k;
}

/* Keep a value in a register that is free instead of on the stack. What the
 * prologue saves is not such a value. */
void armfn_park(const struct frame *f)
{
	static const int order[] = { 3, 2, 1, 0, 8, 4, 5, 6, 7, 9, 10 };
	int i, k, a, b, r;
	unsigned changed, busy, n;
	char s[2 * MAXTEXT];

	for (i = f->body; i < armfn_nlines; i++) {
		if (armfn_line[i].kind != PUSH || armfn_line[i].nregs != 2 || armfn_line[i].reg[1] >= SP
		    || (k = taken_back(i)) < 0 || armfn_line[k].reg[1] >= SP)
			continue;
		a = armfn_line[i].reg[1];
		b = armfn_line[k].reg[1];
		/* the assembler can change R11 */
		changed = BIT(11);
		busy = armfn_line[i].live | BIT(11);
		for (r = i + 1; r < k; r++) {
			changed |= armfn_line[r].defs;
			busy |= armfn_line[r].defs | armfn_line[r].uses | armfn_line[r].live;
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
			armfn_erase(k);
		else {
			sprintf(s, "MOV R%d,R%d", b, r);
			armfn_set(&armfn_line[k], s);
		}
		if (r == a)
			armfn_erase(i--);
		else {
			sprintf(s, "MOV R%d,R%d", r, a);
			armfn_set(&armfn_line[i], s);
		}
		armfn_analyze();
	}
}
