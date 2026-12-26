/* What each instruction uses and changes, jumps, and the places of constants.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "thumb.h"

static unsigned bit(int r)
{
	return r < 0 ? 0 : BIT(r);
}

/* A function in this file, with arguments in registers: args.c */
static bool takes_registers(const struct insn *i)
{
	return i->sym && strncmp(i->sym, ".r_", 3) == 0;
}

/* def: what may change; kill: what certainly gets a new value. */
void masks(struct insn *i)
{
	unsigned d = bit(i->rd), n = bit(i->rn), m = bit(i->rm);

	i->use = 0;
	i->def = d;
	i->kill = 0;
	switch (i->kind) {
	case LABEL:
	case POOL:
	case SKIPPOOL:
		i->def = 0;
		break;
	case LDRC:
		break;
	case MOVI:
		i->def |= NZ;
		break;
	case MOV:
		i->use = m;
		if (i->setflags)
			i->def |= NZ;
		break;
	case MVNS:
		i->use = m;
		i->def |= NZ;
		break;
	case ADD3:
	case SUB3:
	case ADDI:
	case NEGS:
		i->use = n | m;
		i->def |= FLAGS;
		break;
	case ALU:
		i->use = d | m;
		i->def |= NZ;
		if (strcmp(i->name, "adcs") == 0 || strcmp(i->name, "sbcs") == 0) {
			i->use |= CV;
			i->def |= CV;
		}
		break;
	case SHIFTI:
	case SHIFTR:
		/* V keeps its value, and a shift by 0 also C */
		i->use = i->kind == SHIFTR ? d | m : m;
		i->kill = d | NZ;
		i->def |= FLAGS;
		break;
	case EXTEND:
		i->use = m;
		break;
	case CMPI:
	case CMPR:
		i->use = n | m;
		i->def = i->kind == CMPR && i->name && i->name[0] == 't' ? NZ : FLAGS;
		break;
	case LOAD:
	case LOADX:
		i->use = n | m;
		break;
	case STORE:
	case STOREX:
		i->use = d | n | m;
		i->def = 0;
		break;
	case LOADM:
		i->use = n;
		i->def = n | i->regs;
		break;
	case STOREM:
		i->use = n | i->regs;
		i->def = n;
		break;
	case ADDH:
		i->use = d | m;
		break;
	case SPADJ:
		i->use = i->def = BIT(SP);
		break;
	case ADDSP:
		i->use = BIT(SP);
		break;
	case PUSH:
		i->use = i->regs | BIT(SP);
		i->def = BIT(SP);
		break;
	case POP:
		i->use = BIT(SP);
		i->def = i->regs | BIT(SP);
		break;
	case RETURN:
		/* the result, and what a function must keep */
		i->use = BIT(0) | BIT(1) | BIT(4) | BIT(5) | BIT(SP);
		i->use &= ~i->regs;
		i->def = 0;
		break;
	case CALL:
	case CALLR:
		i->use = m | BIT(SP);
		if (i->kind == CALL && (!i->sym || i->sym[0] != '_'))
			i->use |= takes_registers(i) ? (unsigned)i->imm : 15;
		i->def = 15 | BIT(6) | BIT(12) | BIT(LR) | FLAGS;
		break;
	case JUMP:
		i->def = 0;
		break;
	case BRANCH:
		/* eq ne | cs cc | mi pl | vs vc | hi ls ge lt gt le */
		i->use = i->cond < 2 || (i->cond >> 1) == 2 ? NZ
			: i->cond < 8 ? CV : FLAGS;
		i->def = 0;
		break;
	case JUMPR:
		i->use = i->rm != LR ? ALL
			: BIT(0) | BIT(1) | BIT(4) | BIT(5) | BIT(SP) | BIT(LR);
		i->def = 0;
		break;
	}
	if (!i->kill)
		i->kill = i->def;
}

bool ends_block(const struct insn *i)
{
	return i->kind == JUMP || i->kind == RETURN || i->kind == JUMPR;
}

static bool is_jump(const struct insn *i)
{
	return i->kind == JUMP || i->kind == BRANCH;
}

void index_labels(void)
{
	int i;

	for (i = 0; i < nlabels; i++) {
		labels[i].at = -1;
		labels[i].uses = 0;
	}
	for (i = 0; i < ncode; i++) {
		masks(&code[i]);
		if (code[i].kind == LABEL)
			labels[code[i].label].at = i;
		else if (is_jump(&code[i]))
			labels[code[i].label].uses++;
	}
}

void liveness(void)
{
	unsigned *in = calloc(nlabels + 1, sizeof *in);
	bool changed;
	int i;

	if (!in)
		abort();
	index_labels();
	do {
		unsigned live = ALL;

		changed = false;
		for (i = ncode - 1; i >= 0; i--) {
			struct insn *c = &code[i];

			if (c->kind == JUMP)
				live = in[c->label];
			else if (c->kind == BRANCH)
				live |= in[c->label];
			else if (ends_block(c))
				live = 0;
			c->live = live;
			live = (live & ~c->kill) | c->use;
			if (c->kind == LABEL && in[c->label] != live) {
				in[c->label] = live;
				changed = true;
			}
		}
	} while (changed);
	free(in);
}

/* What a call adds to SP. A function leaves its arguments. The helpers that
 * the table of mcg calls have them in registers. The others are different:
 * .bls4 takes three words from the stack, .fef8 leaves one more. */
static int popped(const struct insn *c)
{
	static const char *const in_registers[] = {
		"adf", "sbf", "mlf", "dvf", "cmf",
		"cff", "cfi", "cfu", "cif", "cuf",
		"mli", "dvi", "dvu", "rmi", "rmu", "sli", "sri", "sru", 0
	};
	int i;

	if (c->kind == CALLR || c->sym[0] == '_' || takes_registers(c))
		return 0;
	if (strcmp(c->sym, ".bls4") == 0)
		return 12;
	for (i = 0; in_registers[i]; i++)
		if (strncmp(c->sym + 1, in_registers[i], 3) == 0
		    && c->sym[4] >= '0' && c->sym[4] <= '9')
			return 0;
	return UNKNOWN_SP;
}

/* SP - FP before each instruction, if it is the same on each way there. */
void stack_depth(void)
{
	enum { NONE = INT32_MAX };
	int *in = malloc((nlabels + 1) * sizeof *in);
	bool changed;
	int i;

	if (!in)
		abort();
	for (i = 0; i < nlabels; i++)
		in[i] = labels[i].entry ? UNKNOWN_SP : NONE;
	do {
		int sp = UNKNOWN_SP;

		changed = false;
		for (i = 0; i < ncode; i++) {
			struct insn *c = &code[i];

			if (c->kind == LABEL || is_jump(c)) {
				int *l = &in[c->label], old = *l;

				if (*l == NONE)
					*l = sp;
				else if (sp != NONE && sp != *l)
					*l = UNKNOWN_SP;
				if (*l != old)
					changed = true;
				if (c->kind == LABEL)
					sp = *l;
			}
			c->sp = sp == NONE ? UNKNOWN_SP : sp;
			if (ends_block(c))
				sp = NONE;
			if (sp == NONE)
				continue;
			if (c->kind == ADDSP && c->rd == FP)
				sp = -c->imm;
			else if (c->kind == MOV && c->rd == SP && c->rm == FP)
				sp = 0;
			else if (c->def & BIT(FP))
				sp = UNKNOWN_SP;
			else if (c->kind == CALL || c->kind == CALLR) {
				int n = popped(c);

				if (sp != UNKNOWN_SP)
					sp = n == UNKNOWN_SP ? n : sp + n;
			} else if (c->def & BIT(SP) && sp != UNKNOWN_SP) {
				int n = 0;
				unsigned regs;

				for (regs = c->regs; regs; regs &= regs - 1)
					n += 4;
				if (c->kind == SPADJ)
					sp += c->imm;
				else if (c->kind == PUSH)
					sp -= n;
				else if (c->kind == POP)
					sp += n;
				else
					sp = UNKNOWN_SP;
			}
		}
	} while (changed);
	free(in);
}

/* ---------- jumps ---------- */

/* The first instruction at or after i that is not a label. */
static int skip_labels(int i)
{
	while (i < ncode && code[i].kind == LABEL)
		i++;
	return i;
}

/* Where a jump to this label ends. */
static int final_label(int l)
{
	int steps;

	for (steps = 0; steps < 20; steps++) {
		int i = skip_labels(labels[l].at);

		if (i >= ncode || code[i].kind != JUMP || code[i].label == l)
			break;
		l = code[i].label;
	}
	return l;
}

static bool leads_to(int i, int l)
{
	for (; i < ncode && code[i].kind == LABEL; i++)
		if (code[i].label == l)
			return true;
	return false;
}

/* A condition that is true if one of these is, or -1. */
static int either(int a, int b)
{
	/* less, equal, greater: 4, 2, 1; signed or not: 8, 16 */
	static const signed char sets[] = {
		2 + 24, 5 + 24, 3 + 16, 4 + 16, 0, 0, 0, 0,
		1 + 16, 6 + 16, 3 + 8, 4 + 8, 1 + 8, 6 + 8
	};
	int both = sets[a] & sets[b] & 24, set = (sets[a] | sets[b]) & 7, c;

	if (!sets[a] || !sets[b] || !both)
		return -1;
	for (c = 0; c < 14; c++)
		if ((sets[c] & 7) == set && sets[c] & both)
			return c;
	return -1;
}

bool clean_jumps(void)
{
	bool changed = false, again;
	int i;

	do {
		bool reached = true;

		again = false;
		index_labels();
		for (i = 0; i < ncode; i++) {
			struct insn *c = &code[i];

			if (c->kind == LABEL) {
				if (!labels[c->label].uses && !labels[c->label].entry)
					delete(i);
				else
					reached = true;
			} else if (!reached)
				delete(i);
			if (reached && ends_block(c))
				reached = false;
		}
		again |= compact();
		index_labels();
		for (i = 0; i < ncode; i++) {
			struct insn *c = &code[i];
			int l, to;

			if (!is_jump(c))
				continue;
			l = final_label(c->label);
			if (l != c->label) {
				c->label = l;
				again = true;
			}
			if (leads_to(i + 1, l)) {
				delete(i);
				continue;
			}
			if (c->kind == BRANCH && i + 1 < ncode && code[i + 1].kind == JUMP
			    && leads_to(i + 2, l)) {
				c->cond ^= 1;
				c->label = code[i + 1].label;
				delete(i + 1);
				again = true;
				i++;
				continue;
			}
			if (c->kind == BRANCH && i + 1 < ncode
			    && code[i + 1].kind == BRANCH && code[i + 1].label == l) {
				int cond = either(c->cond, code[i + 1].cond);

				if (cond >= 0) {
					code[i + 1].cond = cond;
					delete(i);
					again = true;
					continue;
				}
			}
			to = skip_labels(labels[l].at);
			if (c->kind == JUMP && to < ncode
			    && (code[to].kind == RETURN || code[to].kind == JUMPR)) {
				*c = code[to];
				again = true;
			}
		}
		again |= compact();
		changed |= again;
	} while (again);
	index_labels();
	return changed;
}

/* A run of code that is only left by a jump goes to a jump to it. */
bool order_blocks(void)
{
	struct run { int from, to, next, head; } *run;
	struct insn *old;
	int nruns = 0, i, j, n;
	bool changed = false;

	run = malloc((ncode + 1) * sizeof *run);
	old = malloc((ncode + 1) * sizeof *old);
	if (!run || !old)
		abort();
	for (i = 0; i < ncode; i = j) {
		for (j = i; j < ncode && !ends_block(&code[j]); j++)
			;
		if (j < ncode)
			j++;
		run[nruns] = (struct run){ i, j, -1, nruns };
		nruns++;
	}
	for (i = 0; i < nruns; i++) {
		const struct insn *last = &code[run[i].to - 1];
		int h;

		if (last->kind != JUMP)
			continue;
		for (j = 1; j < nruns; j++)
			if (leads_to(run[j].from, last->label))
				break;
		/* it already follows another, or it is the start of this one */
		if (j >= nruns || run[j].head != j)
			continue;
		for (h = i; run[h].head != h; h = run[h].head)
			;
		if (h == j)
			continue;
		run[i].next = j;
		run[j].head = i;
		changed = true;
	}
	if (changed) {
		memcpy(old, code, ncode * sizeof *code);
		for (i = n = 0; i < nruns; i++) {
			if (run[i].head != i)
				continue;
			for (j = i; j >= 0; j = run[j].next) {
				int length = run[j].to - run[j].from;

				if (run[j].next >= 0)
					length--;	/* the jump */
				memcpy(code + n, old + run[j].from, length * sizeof *code);
				n += length;
			}
		}
		ncode = n;
		index_labels();
	}
	free(run);
	free(old);
	return changed;
}

/* ---------- constants after the code ---------- */

enum { REACH = 1000 };		/* of an LDR from a pool: 1020, less some space */

static int *address;		/* of each instruction, and the end */

static bool same_constant(const struct insn *a, const struct insn *b)
{
	if (a->imm != b->imm || !a->sym != !b->sym)
		return false;
	return !a->sym || strcmp(a->sym, b->sym) == 0;
}

static int size_of(const struct insn *i)
{
	switch (i->kind) {
	case LABEL:
		return 0;
	case JUMP:
	case BRANCH:
		return i->size;
	case CALL:
		return 4;
	default:
		return 2;
	}
}

void layout(int start)
{
	int i, at = start;

	for (i = 0; i < ncode; i++) {
		const struct insn *c = &code[i];

		address[i] = at;
		if (c->kind == POOL || c->kind == SKIPPOOL) {
			if (c->kind == SKIPPOOL)
				at += 2;
			at = (at + 3) & ~3;
			address[i] = at;	/* of the first constant */
			at += 4 * (c->imm - c->label);
		} else
			at += size_of(c);
	}
	address[i] = at;
}

/* The constants of the instructions from..to go in one pool. */
static struct insn make_pool(enum kind kind, int from, int to)
{
	struct insn pool = new_insn(kind, -1, -1, -1, 0);
	int i, j;

	pool.label = nlabels;
	for (i = from; i < to; i++) {
		if (code[i].kind != LDRC)
			continue;
		for (j = from; j < i; j++)
			if (code[j].kind == LDRC && same_constant(&code[i], &code[j]))
				break;
		code[i].label = j < i ? code[j].label : new_label();
	}
	pool.imm = nlabels;
	return pool;
}

static void place_pools(void)
{
	int i, from = 0, first = -1, count = 0, at = 0, barrier = -1;

	for (i = 0; i < ncode; i++) {
		struct insn *c = &code[i];

		if (c->kind == LDRC) {
			if (first < 0)
				first = at;
			count++;
		}
		at += size_of(c);
		if (first >= 0 && at + 4 * count - first > REACH) {
			struct insn pool;
			bool jump = barrier < 0;
			int place = jump ? i : barrier + 1;

			pool = make_pool(jump ? SKIPPOOL : POOL, from, place);
			insert(place, pool);
			/* go on after it */
			from = place + 1;
			i = place;
			first = barrier = -1;
			count = 0;
			continue;
		}
		if (ends_block(c) && first >= 0)
			barrier = i;
	}
	if (first >= 0)
		insert(ncode, make_pool(POOL, from, ncode));
}

/* Jumps that do not reach their label become longer. */
static bool grow(void)
{
	bool grown = false;
	int i;

	index_labels();
	for (i = 0; i < ncode; i++) {
		struct insn *c = &code[i];
		int distance, need = c->size;

		if (!is_jump(c))
			continue;
		distance = address[labels[c->label].at] - address[i] - 4;
		if (c->kind == JUMP)
			need = distance < -2048 || distance > 2046 ? 4 : 2;
		else if (distance < -256 || distance > 254)
			/* its jump comes 2 later */
			need = distance < -2040 || distance > 2040 ? 6 : 4;
		if (need > c->size) {
			c->size = need;
			grown = true;
		}
	}
	return grown;
}

void place_constants(void)
{
	bool grown;
	int i;

	for (i = 0; i < ncode; i++)
		code[i].size = is_jump(&code[i]) ? 2 : 0;
	do {
		for (i = 0; i < ncode; i++)
			if (code[i].kind == POOL || code[i].kind == SKIPPOOL)
				delete(i);
		compact();
		place_pools();
		address = realloc(address, (ncode + 1) * sizeof *address);
		if (!address)
			abort();
		/* a function can start at any even address */
		layout(0);
		grown = grow();
		layout(2);
		grown |= grow();
	} while (grown);
}
