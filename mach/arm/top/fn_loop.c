/* ARM loop hoisting, loop rotation, conditional execution, and joins. */
#include "fn_internal.h"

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
int armfn_entry(int first, int last)
{
	int i, from = -1;

	for (i = 0; i < armfn_nlines; i++)
		if ((i < first || i > last) && armfn_line[i].kind == BRANCH
		    && armfn_line[i].to >= first && armfn_line[i].to <= last) {
			if (from >= 0)
				return -1;
			from = i;
		}
	if (first == 0)
		return -1;
	if (from < 0)
		return armfn_line[first - 1].kind == RETURN || (armfn_line[first - 1].kind == BRANCH
		    && !armfn_line[first - 1].conditional) ? -1 : first;
	return from == first - 1 && !armfn_line[from].conditional && !armfn_line[from].table ? from : -1;
}

/* The loop does not change what the line uses. */
static bool unchanged(const struct line *l, int first, int last)
{
	int i, k;

	for (k = 1; k < l->nregs; k++) {
		if (l->reg[k] == SP)
			return false;
		for (i = first; i <= last; i++)
			if (&armfn_line[i] != l && (armfn_line[i].defs & BIT(l->reg[k])))
				return false;
		if (l->reg[k] == l->reg[0])
			return false;
	}
	/* a copy is no work */
	return !armfn_is(l, "MOV", 2) || strlen(l->text) != 7;
}

/* Line i adds what changes in the loop, and a load or store adds what does
 * not: exchange them, so that hoist() can move the sum. */
static bool constant_first(int i, int first, int last)
{
	int k, use, changing, fixed;
	const char *sum, *address;
	char s[2 * MAXTEXT], a[MAXTEXT];
	struct line *l = &armfn_line[i], *m;
	unsigned defs = 0;

	if (!armfn_is(l, "ADD", 3) || l->conditional
	    || strncmp(l->text, "ADD \1,\2,\3", 9) != 0)
		return false;
	sum = l->text + 9;
	if (*sum != '\0' && strncmp(sum, ",LSL#", 5) != 0)
		return false;
	use = armfn_last_use(i, l->reg[0]);
	if (use <= i || use > last || armfn_modified(i, use, l->reg[0]))
		return false;
	m = &armfn_line[use];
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
		if ((armfn_line[k].uses & BIT(l->reg[0])) || (armfn_line[k].defs & BIT(changing)))
			return false;
	for (k = first; k <= last; k++)
		defs |= armfn_line[k].defs;
	if (!(defs & BIT(changing)) || (defs & (BIT(fixed) | BIT(l->reg[1])))
	    || l->reg[1] == SP || fixed == SP)
		return false;

	sprintf(a, "%.*s", (int) strlen(address) - 1, address);
	sprintf(s, "%.*s R%d,[R%d,R%d%s]", (int) strcspn(m->text, " "), m->text,
	    m->reg[0], l->reg[0], changing, sum);
	armfn_set(m, s);
	sprintf(s, "ADD R%d,R%d,R%d%s", l->reg[0], l->reg[1], fixed, a);
	armfn_set(l, s);
	return true;
}

static void hoist(int first, int last, unsigned saved)
{
	int at = armfn_entry(first, last), i, k, r, use;
	unsigned busy, available, changed;
	char s[2 * MAXTEXT];

	if (at < 0)
		return;
	busy = armfn_line[at].kind == BRANCH ? armfn_line[at].live : 0;
	for (i = first; i <= last; i++) {
		if (armfn_line[i].kind == CALL || armfn_line[i].kind == PUSH || armfn_line[i].kind == POP
		    || armfn_line[i].kind == RETURN)
			return;
		busy |= armfn_line[i].defs | armfn_line[i].uses | armfn_line[i].live;
	}
	available = (SCRATCH | BIT(LR) | saved) & ~busy;

	for (i = first; i <= last; i++)
		if (constant_first(i, first, last))
			armfn_analyze();
	for (i = first; i <= last; i++) {
		struct line *l = &armfn_line[i];

		if (l->kind != ALU || !armfn_computes(l) || (l->uses & FLAGS)
		    || !unchanged(l, first, last))
			continue;
		r = l->reg[0];
		use = armfn_last_use(i, r);
		if (use <= i) {
			/* the only value of this register in the loop, as after an
			 * inner loop was changed */
			for (k = first; k <= last; k++)
				if (k != i && (armfn_line[k].defs & BIT(r)))
					break;
			if (k > last && !((armfn_line[at].kind == BRANCH ? armfn_line[at].live
			    : armfn_line[first].live) & BIT(r))) {
				armfn_print(l, s);
				armfn_erase(i);
				armfn_insert(at, s);
				at++;
				first++;
				armfn_analyze();
			}
			continue;
		}
		if (armfn_modified(i, use, r))
			continue;
		/* it can be there already, if nothing has overwritten it */
		changed = 0;
		for (k = at - 1; k >= 0 && k >= at - 6 && !armfn_ends_block(&armfn_line[k]); k--) {
			if (armfn_line[k].kind == ALU && same_value(&armfn_line[k], l)
			    && (available & BIT(armfn_line[k].reg[0] + 16))
			    && !(changed & BIT(armfn_line[k].reg[0])))
				break;
			changed |= armfn_line[k].defs;
		}
		if (k < 0 || k < at - 6 || armfn_ends_block(&armfn_line[k])) {
			static const int order[] = { 8, 3, 2, 1, 0, 14, 4, 5, 6, 7, 9, 10 };
			unsigned n;

			for (n = 0; n < sizeof order / sizeof *order; n++)
				if (available & BIT(order[n]))
					break;
			if (n == sizeof order / sizeof *order)
				continue;
			k = order[n];
			armfn_save(i, use);
			if (!armfn_rename_value(i, use, r, k)) {
				armfn_restore(i, use);
				continue;
			}
			armfn_print(&armfn_line[i], s);
			available = (available & ~BIT(k)) | BIT(k + 16);
			armfn_erase(i);
			armfn_insert(at, s);
			at++;
			first++;
		} else {
			k = armfn_line[k].reg[0];
			armfn_save(i, use);
			if (!armfn_rename_value(i, use, r, k)) {
				armfn_restore(i, use);
				continue;
			}
			armfn_erase(i);
			last--;
			i--;
		}
		armfn_analyze();
	}
}

void armfn_loops(unsigned saved)
{
	int i, span;

	/* the inner loops first */
	for (span = 1; span < armfn_nlines; span *= 2)
		for (i = 0; i < armfn_nlines; i++)
			if (armfn_line[i].kind == BRANCH && armfn_line[i].to < i
			    && i - armfn_line[i].to >= span && i - armfn_line[i].to < 2 * span)
				hoist(armfn_line[i].to, i, saved);
}

/* A few lines without calls: worth two more instructions */
static bool short_loop(int first, int last)
{
	int i;

	if (last - first > 30)
		return false;
	for (i = first; i <= last; i++)
		if (armfn_line[i].kind == CALL || armfn_line[i].kind == RETURN)
			return false;
	return true;
}

/* L: compare : Bcc out : ... : BAL L : out:	The test goes to the end. */
void armfn_rotate(void)
{
	int i;

	for (i = 0; i + 1 < armfn_nlines; i++) {
		int top, c;
		char s[2 * MAXTEXT], name[MAXTEXT];

		bool near;

		if (armfn_line[i].kind != BRANCH || armfn_line[i].conditional || armfn_line[i].table
		    || armfn_line[i].to >= i)
			continue;
		top = armfn_line[i].to;
		near = armfn_line[top + 2].to == i + 1;
		if (top + 2 >= i || armfn_line[top + 2].kind != BRANCH || !armfn_line[top + 2].conditional
		    || (!near && !short_loop(top, i)) || !(armfn_line[top + 1].defs & FLAGS)
		    || armfn_line[top + 1].conditional || armfn_ends_block(&armfn_line[top + 1])
		    || strlen(armfn_line[top].target) > 30)
			continue;
		memcpy(name, armfn_line[top + 2].text + 1, 2);
		name[2] = '\0';
		c = armfn_find(name, armfn_conditions);
		if (c < 0)
			continue;
		sprintf(name, "%.30st", armfn_line[top].target);
		armfn_print(&armfn_line[top + 1], s);
		armfn_set(&armfn_line[i], s);
		sprintf(s, "B%s %s", armfn_inverse[c], name);
		armfn_insert(i + 1, s);
		if (!near) {
			sprintf(s, "BAL %s", armfn_line[top + 2].target);
			armfn_insert(i + 2, s);
		}
		sprintf(s, "%s:", name);
		armfn_insert(top + 3, s);
		armfn_analyze();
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
		    && (!armfn_number(l, &n) || (n >= 0 && n <= 255));
	return strchr(l->text, '[') != 0 && strstr(l->text, "],") == 0;
}

static void make_conditional(struct line *l, const char *condition)
{
	char s[2 * MAXTEXT], new[2 * MAXTEXT + 16], *p;

	armfn_print(l, s);
	p = strchr(s, ' ');
	if (!p)
		return;
	*p = '\0';
	snprintf(new, sizeof new, "%s.%s %s", s, condition, p + 1);
	armfn_set(l, new);
}

int armfn_references(int to)
{
	int i, n = 0;

	for (i = 0; i < armfn_nlines; i++)
		if (armfn_line[i].kind == BRANCH && armfn_line[i].to == to)
			n++;
	return n;
}

void armfn_conditional(void)
{
	int i, k, a, b, c;
	char name[3];

	for (i = 0; i + 2 < armfn_nlines; i++) {
		if (armfn_line[i].kind != BRANCH || !armfn_line[i].conditional || armfn_line[i].table
		    || armfn_line[i].to <= i)
			continue;
		memcpy(name, armfn_line[i].text + 1, 2);
		name[2] = '\0';
		c = armfn_find(name, armfn_conditions);
		if (c < 0)
			continue;
		for (a = i + 1; a < armfn_nlines && a <= i + 3 && can_be_conditional(&armfn_line[a]); a++)
			;
		if (a == i + 1 || a >= armfn_nlines)
			continue;
		if (armfn_line[i].to == a) {
			for (k = i + 1; k < a; k++)
				make_conditional(&armfn_line[k], armfn_inverse[c]);
			armfn_erase(i);
			armfn_analyze();
			continue;
		}
		if (a > i + 3 || armfn_line[a].kind != BRANCH || armfn_line[a].conditional
		    || armfn_line[i].to != a + 1 || armfn_references(a + 1) != 1)
			continue;
		for (b = a + 2; b < armfn_nlines && b <= a + 3 && can_be_conditional(&armfn_line[b]); b++)
			;
		if (b == a + 2 || b >= armfn_nlines || armfn_line[a].to != b)
			continue;
		for (k = i + 1; k < a; k++)
			make_conditional(&armfn_line[k], armfn_inverse[c]);
		for (k = a + 2; k < b; k++)
			make_conditional(&armfn_line[k], armfn_conditions[c]);
		armfn_erase(a + 1);
		armfn_erase(a);
		armfn_erase(i);
		armfn_analyze();
	}
}

/* Where branches meet, MOV Rd,Rs: compute the value in Rd in each of them. */
static int source(int end, int d, int s)
{
	int k;

	for (k = end; k >= 0 && !armfn_ends_block(&armfn_line[k]); k--) {
		if (armfn_line[k].defs & BIT(s))
			return armfn_computes(&armfn_line[k])
			    && (armfn_line[k].defs & BIT(d)) == 0 ? k : -1;
		if (((armfn_line[k].defs | armfn_line[k].uses) & BIT(d)) || armfn_line[k].kind == PUSH
		    || armfn_line[k].kind == POP)
			return -1;
	}
	return -1;
}

void armfn_joins(void)
{
	int i, k, d, s, e, pass, n;

	for (i = 1; i + 1 < armfn_nlines; i++) {
		if (armfn_line[i].kind != LABEL || !armfn_is(&armfn_line[i + 1], "MOV", 2)
		    || strlen(armfn_line[i + 1].text) != 7)
			continue;
		d = armfn_line[i + 1].reg[0];
		s = armfn_line[i + 1].reg[1];
		if (d >= SP || s >= SP || d == s || (armfn_line[i + 1].live & BIT(s)))
			continue;
		for (pass = n = 0; pass < 2; pass++) {
			bool good = true;

			for (k = 0; k < armfn_nlines && good; k++) {
				if (k == i)
					e = i - 1;
				else if (armfn_line[k].kind == BRANCH && armfn_line[k].to == i) {
					if (armfn_line[k].conditional)
						good = false;
					e = k - 1;
				} else
					continue;
				if (k == i && (armfn_line[e].kind == RETURN
				    || (armfn_line[e].kind == BRANCH && !armfn_line[e].conditional)))
					continue;
				e = good ? source(e, d, s) : -1;
				if (e < 0)
					good = false;
				else if (pass == 1) {
					int last = k - 1;

					good = armfn_rename_value(e, last, s, d);
				} else {
					/* would it be legal? */
					armfn_save(e, k - 1);
					good = armfn_rename_value(e, k - 1, s, d);
					armfn_restore(e, k - 1);
					n++;
				}
			}
			if (!good)
				break;
		}
		if (pass == 2 && n > 0) {
			armfn_erase(i + 1);
			armfn_analyze();
		}
	}
}

/* Division by a constant: Hacker's Delight, chapter 10. An unsigned divisor is
 * less than 2^31. */

