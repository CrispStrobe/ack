/* What is in the registers: addresses and constants go into the instructions
 * that use them, copies disappear.
 *
 * Loads and stores of variables stay as they are, in number and order: which
 * ones are volatile is not known here.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "thumb.h"

/* The content of a register, as far as it is known. */
struct value
{
	enum { NOTHING, CONSTANT, SYMBOL, SUM, TWO } kind;
	int32_t offset;
	const char *sym;		/* SYMBOL */
	int base, index;		/* SUM: base + offset; TWO: base + index */
	unsigned version, version2;	/* of these registers */
	bool easy;			/* made by one ADD from SP */
	enum { ANY, U8, S8, U16, S16 } range;
};

static struct value value[16];
static unsigned version[16];

static bool low(int r)
{
	return r >= 0 && r <= 7;
}

static bool current(const struct value *v)
{
	if (v->kind == SUM)
		return version[v->base] == v->version;
	if (v->kind == TWO)
		return version[v->base] == v->version
			&& version[v->index] == v->version2;
	return v->kind != NOTHING;
}

static struct value sum(int base, int32_t offset)
{
	struct value v = { .kind = SUM, .offset = offset, .base = base };

	v.version = version[base];
	return v;
}

static struct value constant(int32_t n)
{
	struct value v = { .kind = CONSTANT, .offset = n };

	return v;
}

/* What is in r: at least r itself. */
static struct value content(int r)
{
	if (current(&value[r]))
		return value[r];
	return sum(r, 0);
}

static struct value plus(struct value v, int32_t n)
{
	if (v.kind == TWO && n != 0)
		v.kind = NOTHING;
	v.offset = (int32_t)((uint32_t)v.offset + (uint32_t)n);
	v.easy = false;
	v.range = ANY;
	return v;
}

static bool same(const struct value *a, const struct value *b)
{
	if (a->kind != b->kind || a->offset != b->offset)
		return false;
	switch (a->kind) {
	case CONSTANT:
		return true;
	case SYMBOL:
		return strcmp(a->sym, b->sym) == 0;
	case SUM:
		return a->base == b->base && a->version == b->version;
	case TWO:
		return (a->base == b->base && a->version == b->version
				&& a->index == b->index && a->version2 == b->version2)
			|| (a->base == b->index && a->version == b->version2
				&& a->index == b->base && a->version2 == b->version);
	default:
		return false;
	}
}

static bool is_constant(int r, int32_t *n)
{
	if (r < 0 || value[r].kind != CONSTANT)
		return false;
	*n = value[r].offset;
	return true;
}

/* The oldest low register with the same content. */
static int original(int r)
{
	if (low(r) && value[r].kind == SUM && value[r].offset == 0
	    && current(&value[r]) && low(value[r].base))
		return value[r].base;
	return r;
}

/* The bytes of a load or store. */
static int width(const struct insn *i)
{
	const char *s = i->name + 3;

	if (*s == 's')
		s++;
	return *s == 'b' ? 1 : *s == 'h' ? 2 : 4;
}

static bool fits(const struct insn *i, int32_t offset)
{
	int w = width(i);

	return offset >= 0 && offset % w == 0 && offset / w <= 31;
}

/* LOAD or STORE: the best address. True if *before has to come first. */
static bool improve_address(struct insn *i, struct insn *before, bool *changed)
{
	struct value v;
	int32_t offset, at;

	if (i->rn == SP)
		return false;
	v = content(i->rn);
	if (v.kind == TWO && i->imm == 0) {
		i->kind = i->kind == LOAD ? LOADX : STOREX;
		i->rn = v.base;
		i->rm = v.index;
		*changed = true;
		return false;
	}
	if (v.kind == SYMBOL) {
		int r;

		/* another register can have an address close by */
		for (r = 0; r < i->rn; r++)
			if (!(i->def & BIT(r)) && value[r].kind == SYMBOL && strcmp(value[r].sym, v.sym) == 0
			    && fits(i, v.offset + i->imm - value[r].offset)) {
				i->imm += v.offset - value[r].offset;
				i->rn = r;
				*changed = true;
				break;
			}
		return false;
	}
	if (v.kind != SUM || v.base == i->rn)
		return false;
	offset = v.offset + i->imm;
	if (low(v.base) && fits(i, offset)) {
		i->rn = v.base;
		i->imm = offset;
		*changed = true;
		return false;
	}
	if (v.base != FP || i->sp == UNKNOWN_SP)
		return false;
	at = offset - i->sp;
	if (at < 0 || at > 1020)
		return false;
	if (width(i) == 4 && at % 4 == 0) {
		i->rn = SP;
		i->imm = at;
		*changed = true;
		return false;
	}
	/* the register of the address is free after this: make it again */
	if (v.easy || at % width(i) != 0
	    || (i->live & BIT(i->rn) && !(i->def & BIT(i->rn)))
	    || (i->kind == STORE && i->rd == i->rn))
		return false;
	*before = new_insn(ADDSP, i->rn, -1, -1, at & ~3);
	before->sp = i->sp;
	before->live = i->live | BIT(i->rn);
	i->imm = at & 3;
	*changed = true;
	return true;
}

/* An address in the frame that is not a multiple of 4: from SP in two steps,
 * instead of a constant and an addition. The first step is *before. */
static bool split_sum(struct insn *i, const struct value *v, struct insn *before)
{
	int32_t at;

	if (v->kind != SUM || v->base != FP || i->live & FLAGS || i->sp == UNKNOWN_SP)
		return false;
	at = v->offset - i->sp;
	if (at < 0 || at > 1020 || at % 4 == 0)
		return false;
	*before = new_insn(ADDSP, i->rd, -1, -1, at & ~3);
	before->live = i->live | BIT(i->rd);
	before->sp = i->sp;
	i->kind = ADDI;
	i->rn = i->rd;
	i->rm = -1;
	i->imm = at & 3;
	return true;
}

/* An addition with this result: is there a shorter one? */
static void improve_sum(struct insn *i, const struct value *v, bool *changed)
{
	int32_t n = v->offset;
	bool noflags = !(i->live & FLAGS), nocarry = !(i->live & CV);
	struct insn j;

	if (v->kind == CONSTANT && noflags) {
		j = new_insn(LDRC, i->rd, -1, -1, n);
	} else if (v->kind == SYMBOL && noflags) {
		j = new_insn(LDRC, i->rd, -1, -1, n);
		j.sym = v->sym;
	} else if (v->kind == SUM && low(v->base) && n == 0 && nocarry) {
		j = new_insn(MOV, i->rd, -1, v->base, 0);
		j.setflags = (i->live & NZ) != 0;
	} else if (v->kind == SUM && low(v->base) && nocarry
		   && ((n >= -7 && n <= 7)
		       || (v->base == i->rd && n >= -255 && n <= 255))) {
		j = new_insn(ADDI, i->rd, v->base, -1, n);
	} else if (v->kind == SUM && v->base == FP && noflags
		   && i->sp != UNKNOWN_SP && n - i->sp >= 0 && n - i->sp <= 1020
		   && (n - i->sp) % 4 == 0) {
		j = new_insn(ADDSP, i->rd, -1, -1, n - i->sp);
	} else
		return;
	if (j.kind == i->kind && j.rn == i->rn && j.rm == i->rm && j.imm == i->imm)
		return;
	j.live = i->live;
	j.sp = i->sp;
	*i = j;
	*changed = true;
}

static void use(int *r, bool *changed)
{
	int o = original(*r);

	if (o != *r) {
		*r = o;
		*changed = true;
	}
}

static int is_extension(const char *name)
{
	return name[3] == 'b' ? name[0] == 'u' ? U8 : S8 : name[0] == 'u' ? U16 : S16;
}

static int loaded_range(const char *name)
{
	static const char *const names[] = { "ldrb", "ldrsb", "ldrh", "ldrsh" };
	static const int ranges[] = { U8, S8, U16, S16 };
	int n;

	for (n = 0; n < 4; n++)
		if (strcmp(name, names[n]) == 0)
			return ranges[n];
	return ANY;
}

/* A number of this range does not change in that extension. */
static bool within(int range, int extension)
{
	return range != ANY && (range == extension
		|| (extension == U16 && range == U8)
		|| (extension == S16 && (range == U8 || range == S8)));
}

/* CMP a, b */
static bool holds(int cond, int32_t a, int32_t b)
{
	uint32_t x = (uint32_t)a, y = (uint32_t)b;
	bool yes = false;

	switch (cond & ~1) {
	case 0:
		yes = a == b;
		break;
	case 2:
		yes = x >= y;
		break;
	case 4:
		yes = (x - y) >> 31;
		break;
	case 6:
		yes = ((x ^ y) & (x ^ (x - y))) >> 31;
		break;
	case 8:
		yes = x > y;
		break;
	case 10:
		yes = a >= b;
		break;
	case 12:
		yes = a > b;
		break;
	}
	return yes != (cond & 1);
}

/* A jump to label l, where a register is tested whose number is known here:
 * the label where that ends, or l. *after is an instruction of old that needs
 * a label before it, or -1. */
static int skip_test(const struct insn *old, int count, int l, int *after)
{
	int i = labels[l].at, n;

	*after = -1;
	while (i < count && old[i].kind == LABEL)
		i++;
	if (i + 2 >= count || old[i].kind != CMPI || old[i + 1].kind != BRANCH
	    || old[i + 1].live & FLAGS || value[old[i].rn].kind != CONSTANT)
		return l;
	n = value[old[i].rn].offset;
	if (holds(old[i + 1].cond, n, old[i].imm))
		return old[i + 1].label;
	if (old[i + 2].kind == LABEL)
		return old[i + 2].label;
	*after = i + 2;
	return new_label();
}

/* What is known at a label if all jumps to it come before it. */
struct known
{
	int jumps;			/* that have not come yet */
	bool any, used;
	struct value value[16];		/* the versions are 0 */
	int tested;
	struct insn compared;
};

static struct known *known;
static int nknown;

static bool same_test(const struct insn *a, const struct insn *b)
{
	return a->kind == b->kind && a->rn == b->rn && a->rm == b->rm
		&& a->imm == b->imm && strcmp(a->name, b->name) == 0;
}

/* From here it can go to label l, too. */
static void remember(int l, int tested, const struct insn *compared)
{
	struct known *k = &known[l];
	int r;

	if (l >= nknown)
		return;
	for (r = 0; r < 16; r++) {
		struct value v = value[r];

		if (!current(&v))
			v.kind = NOTHING;
		v.version = v.version2 = 0;
		if (k->any) {
			if (!same(&k->value[r], &v))
				k->value[r].kind = NOTHING;
			if (k->value[r].range != v.range)
				k->value[r].range = ANY;
			k->value[r].easy &= v.easy;
		} else
			k->value[r] = v;
	}
	if (!k->any) {
		k->tested = tested;
		k->compared = *compared;
	}
	if (k->tested != tested)
		k->tested = -1;
	if (k->compared.kind != LABEL
	    && (compared->kind == LABEL || !same_test(&k->compared, compared)))
		k->compared.kind = LABEL;
	k->any = true;
}

/* At label l; gives false if nothing is known. */
static bool recall(int l, int *tested, struct insn *compared)
{
	struct known *k = &known[l];
	int r;

	if (l >= nknown || k->jumps || !k->any || labels[l].entry)
		return false;
	k->used = true;
	for (r = 0; r < 16; r++)
		version[r]++;
	for (r = 0; r < 16; r++) {
		value[r] = k->value[r];
		if (value[r].kind == SUM || value[r].kind == TWO)
			value[r].version = version[value[r].base];
		if (value[r].kind == TWO)
			value[r].version2 = version[value[r].index];
	}
	*tested = k->tested;
	*compared = k->compared;
	return true;
}

/* Labels for skip_test(). */
static struct { int at, label; } *extra;
static int nextra;

static int skip_from(const struct insn *old, int count, int here, int l)
{
	int after, to, i;

	to = skip_test(old, count, l, &after);
	if (after < 0) {
		/* this jump was not expected there */
		if (to < nknown && known[to].used)
			return l;
		return to;
	}
	/* the new label is not needed after all */
	nlabels--;
	if (after <= here)
		return l;
	for (i = 0; i < nextra; i++)
		if (extra[i].at == after)
			return extra[i].label;
	extra = realloc(extra, (nextra + 1) * sizeof *extra);
	if (!extra)
		abort();
	extra[nextra].at = after;
	extra[nextra].label = new_label();
	return extra[nextra++].label;
}

bool improve_values(void)
{
	struct insn *old, *next = NULL;
	struct insn compared;		/* the flags are from this */
	int oldcount, i, r, tested = -1;
	bool changed = false;

	liveness();
	stack_depth();
	old = malloc((ncode + 1) * sizeof *old);
	if (!old)
		abort();
	memcpy(old, code, ncode * sizeof *code);
	oldcount = ncode;
	ncode = 0;
	memset(value, 0, sizeof value);
	compared = new_insn(LABEL, -1, -1, -1, 0);
	nextra = 0;
	nknown = nlabels;
	known = calloc(nknown + 1, sizeof *known);
	if (!known)
		abort();
	for (i = 0; i < oldcount; i++)
		if (old[i].kind == JUMP || old[i].kind == BRANCH)
			known[old[i].label].jumps++;

	for (i = 0; i < oldcount; i++) {
		struct insn c = old[i], before;
		struct value v = { .kind = NOTHING };
		int32_t n = 0, m = 0;
		bool drop = false;

		next = i + 1 < oldcount ? &old[i + 1] : NULL;

		for (r = 0; r < nextra; r++)
			if (extra[r].at == i) {
				struct insn l = new_insn(LABEL, -1, -1, -1, 0);

				l.label = extra[r].label;
				insert(ncode, l);
				memset(value, 0, sizeof value);
				tested = -1;
				compared.kind = LABEL;
			}

		switch (c.kind) {
		case JUMP:
			r = skip_from(old, oldcount, i, c.label);
			known[c.label].jumps--;
			if (r != c.label) {
				c.label = r;
				changed = true;
			}
			remember(c.label, tested, &compared);
			break;

		case BRANCH:
			known[c.label].jumps--;
			/* equal to a constant: there, or from here on */
			r = compared.rn;
			if (c.cond < 2 && compared.kind == CMPI && low(r)
			    && strcmp(compared.name, "cmp") == 0 && !current(&value[r])) {
				struct value was = value[r], is = constant(compared.imm);

				value[r] = c.cond == 0 ? is : was;
				remember(c.label, tested, &compared);
				value[r] = c.cond == 0 ? was : is;
			} else
				remember(c.label, tested, &compared);
			break;

		case LABEL:
			if (i > 0 && !ends_block(&old[i - 1])) {
				r = skip_from(old, oldcount, i, c.label);
				remember(r, tested, &compared);
				if (r != c.label) {
					struct insn j = new_insn(JUMP, -1, -1, -1, 0);

					j.label = r;
					insert(ncode, j);
					changed = true;
				}
			}
			if (recall(c.label, &tested, &compared))
				break;
			memset(value, 0, sizeof value);
			tested = -1;
			compared.kind = LABEL;
			break;

		case LDRC:
			if (c.sym) {
				v.kind = SYMBOL;
				v.sym = c.sym;
				v.offset = c.imm;
			} else
				v = constant(c.imm);
			for (r = 0; r < 8; r++)
				if (r != c.rd && same(&value[r], &v)
				    && (c.sym || c.imm < 0 || c.imm > 255)) {
					struct insn j = new_insn(MOV, c.rd, -1, r, 0);

					j.live = c.live;
					j.sp = c.sp;
					c = j;
					changed = true;
					break;
				}
			break;

		case MOVI:
			v = constant(c.imm);
			break;

		case MOV:
			if (c.rd == SP) {
				struct value to = content(c.rm);

				if (to.kind == SUM && to.base == FP && c.sp != UNKNOWN_SP) {
					n = to.offset - c.sp;
					if (n == 0)
						drop = true;
					else if (n % 4 == 0 && n >= -508 && n <= 508 && c.rm != FP) {
						c = new_insn(SPADJ, SP, -1, -1, n);
						changed = true;
					}
				}
				break;
			}
			if (c.rm == SP) {
				if (c.sp != UNKNOWN_SP)
					v = sum(FP, c.sp);
				break;
			}
			use(&c.rm, &changed);
			v = content(c.rm);
			if (v.kind == CONSTANT && !(c.live & FLAGS) && low(c.rd))
				improve_sum(&c, &v, &changed);
			break;

		case ADD3:
			use(&c.rn, &changed);
			use(&c.rm, &changed);
			if (is_constant(c.rm, &n))
				v = plus(content(c.rn), n);
			else if (is_constant(c.rn, &n))
				v = plus(content(c.rm), n);
			else {
				v.kind = TWO;
				v.base = c.rn;
				v.index = c.rm;
				v.version = version[c.rn];
				v.version2 = version[c.rm];
				break;
			}
			improve_sum(&c, &v, &changed);
			if (c.kind == ADD3 && split_sum(&c, &v, &before)) {
				insert(ncode, before);
				value[c.rd].kind = NOTHING;
				version[c.rd]++;
				tested = tested == c.rd ? -1 : tested;
				if (compared.use & BIT(c.rd))
					compared.kind = LABEL;
				changed = true;
			}
			break;

		case SUB3:
			use(&c.rn, &changed);
			use(&c.rm, &changed);
			if (is_constant(c.rm, &n) && n != INT32_MIN) {
				v = plus(content(c.rn), -n);
				improve_sum(&c, &v, &changed);
			}
			break;

		case ADDI:
			if (c.imm >= -7 && c.imm <= 7)
				use(&c.rn, &changed);
			v = plus(content(c.rn), c.imm);
			improve_sum(&c, &v, &changed);
			break;

		case ADDSP:
			if (c.sp != UNKNOWN_SP && c.rd != FP) {
				v = sum(FP, c.sp + c.imm);
				v.easy = true;
			}
			break;

		case ADDH:
			if (c.rd == SP && is_constant(c.rm, &n) && n % 4 == 0
			    && n >= -508 && n <= 508) {
				c = new_insn(SPADJ, SP, -1, -1, n);
				changed = true;
			}
			break;

		case NEGS:
		case MVNS:
			use(&c.rm, &changed);
			if (is_constant(c.rm, &n))
				v = constant((int32_t)(c.kind == NEGS ? 0 - (uint32_t)n : ~(uint32_t)n));
			break;

		case ALU:
		case SHIFTR:
			if (c.rm != c.rd)
				use(&c.rm, &changed);
			if (strcmp(c.name, "ands") == 0 && !(c.live & FLAGS)
			    && is_constant(c.rm, &n) && (n == 255 || n == 65535)) {
				struct insn j = new_insn(EXTEND, c.rd, -1, c.rd, 0);

				j.name = n == 255 ? "uxtb" : "uxth";
				v.range = n == 255 ? U8 : U16;
				if (within(value[c.rd].range, v.range)) {
					drop = true;
					break;
				}
				j.live = c.live;
				j.sp = c.sp;
				c = j;
				changed = true;
			}
			break;

		case SHIFTI:
			use(&c.rm, &changed);
			break;

		case EXTEND:
			use(&c.rm, &changed);
			if (within(value[c.rm].range, is_extension(c.name))
			    || (is_constant(c.rm, &n) && n >= 0 && n < 128)) {
				c = new_insn(MOV, c.rd, -1, c.rm, 0);
				c.live = old[i].live;
				c.sp = old[i].sp;
				v = content(c.rm);
				changed = true;
			} else
				v.range = is_extension(c.name);
			break;

		case CMPR:
			use(&c.rn, &changed);
			use(&c.rm, &changed);
			if (c.name[2] == 'p' && is_constant(c.rm, &n) && n >= 0 && n <= 255) {
				struct insn j = new_insn(CMPI, -1, c.rn, -1, n);

				j.name = c.name;
				j.live = c.live;
				j.sp = c.sp;
				c = j;
				changed = true;
			}
			break;

		case CMPI:
			use(&c.rn, &changed);
			if (c.imm != 0)
				break;
			/* there is no overflow in this */
			if (next && next->kind == BRANCH && (next->cond == 10 || next->cond == 11)) {
				next->cond = next->cond == 10 ? 5 : 4;
				changed = true;
			}
			if (tested == c.rn && next && next->kind == BRANCH
			    && (next->cond < 2 || (next->cond >> 1) == 2)
			    && !(next->live & FLAGS))
				drop = true;
			break;

		case STORE:
			use(&c.rd, &changed);
			/* fall through */
		case LOAD:
			if (improve_address(&c, &before, &changed)) {
				insert(ncode, before);
				value[before.rd].kind = NOTHING;
				version[before.rd]++;
				tested = tested == before.rd ? -1 : tested;
			}
			if (c.kind == LOAD || c.kind == LOADX)
				v.range = loaded_range(c.name);
			break;

		case STOREX:
			use(&c.rd, &changed);
			/* fall through */
		case LOADX:
			use(&c.rn, &changed);
			use(&c.rm, &changed);
			if (strncmp(c.name + 3, "s", 1) != 0
			    && (is_constant(c.rm, &n) || is_constant(c.rn, &m))) {
				bool swap = !is_constant(c.rm, &n);
				struct insn j = c;

				if (swap)
					n = m;
				j.kind = c.kind == LOADX ? LOAD : STORE;
				if (fits(&j, n)) {
					j.rn = swap ? c.rm : c.rn;
					j.rm = -1;
					j.imm = n;
					c = j;
					changed = true;
				}
			}
			if (c.kind == LOAD || c.kind == LOADX)
				v.range = loaded_range(c.name);
			break;

		case PUSH:
			for (r = 0; r < 8; r++)
				if (c.regs == BIT(r) && original(r) != r) {
					c.regs = BIT(original(r));
					changed = true;
					break;
				}
			break;

		default:
			break;
		}

		masks(&c);
		/* it has this value already */
		if (!drop && c.rd >= 0 && c.def && low(c.rd) && !(c.def & BIT(SP))
		    && !(c.live & c.def & FLAGS) && c.kind != LOAD && c.kind != LOADX
		    && v.kind != NOTHING && current(&value[c.rd]) && same(&value[c.rd], &v))
			drop = true;
		if (!drop && c.kind == MOV && c.rd == c.rm && !(c.live & c.def & FLAGS))
			drop = true;
		if ((c.kind == CMPI || c.kind == CMPR) && compared.kind == c.kind
		    && compared.rn == c.rn && compared.rm == c.rm
		    && compared.imm == c.imm && strcmp(compared.name, c.name) == 0)
			drop = true;
		if (drop) {
			changed = true;
			continue;
		}
		if (c.def & (FLAGS | compared.use))
			compared.kind = LABEL;
		if (c.kind == CMPI || c.kind == CMPR)
			compared = c;

		for (r = 0; r < 16; r++)
			if (c.def & BIT(r)) {
				version[r]++;
				value[r].kind = NOTHING;
				value[r].range = ANY;
				if (tested == r)
					tested = -1;
			}
		if (c.def & NZ)
			tested = c.rd >= 0 && c.kind != CALL ? c.rd : -1;
		if (c.rd >= 0 && c.def & BIT(c.rd) && c.rd != SP) {
			/* its own old content is gone */
			if (!current(&v) && v.kind != NOTHING)
				v.kind = NOTHING;
			if (v.kind == SUM && v.base == c.rd)
				v.kind = NOTHING;
			value[c.rd] = v;
		}
		insert(ncode, c);
	}
	free(old);
	free(known);
	index_labels();
	return changed;
}

/* The address of a part of a variable, only for loads and stores: the address
 * of the whole does as well, and more often it is there already. */
bool share_addresses(void)
{
	bool changed = false;
	int i, j;

	liveness();
	for (i = 0; i < ncode; i++) {
		struct insn *c = &code[i];
		int32_t n = c->imm;

		if (c->kind != LDRC || !c->sym || n <= 0 || n > 124)
			continue;
		for (j = i + 1; j < ncode; j++) {
			struct insn *u = &code[j];

			if (u->kind == LABEL || ends_block(u))
				break;
			if (u->use & BIT(c->rd)
			    && ((u->kind != LOAD && u->kind != STORE) || u->rn != c->rd
				|| (u->kind == STORE && u->rd == c->rd)
				|| !fits(u, u->imm + n)))
				break;
			if (u->kill & BIT(c->rd) || !(u->live & BIT(c->rd)))
				break;
			if (u->kind == BRANCH)
				break;
		}
		/* ended by its last use, not by something else */
		if (j == ncode || code[j].kind == LABEL || code[j].kind == BRANCH
		    || ends_block(&code[j])
		    || (code[j].use & BIT(c->rd)
			&& ((code[j].kind != LOAD && code[j].kind != STORE)
			    || code[j].rn != c->rd
			    || (code[j].kind == STORE && code[j].rd == c->rd)
			    || !fits(&code[j], code[j].imm + n))))
			continue;
		for (; j > i; j--)
			if (code[j].use & BIT(c->rd))
				code[j].imm += n;
		c->imm = 0;
		changed = true;
	}
	return changed;
}

/* ---------- what nobody needs ---------- */

bool remove_dead(void)
{
	bool changed = false;
	int i;

	do {
		liveness();
		for (i = 0; i < ncode; i++) {
			struct insn *c = &code[i];

			switch (c->kind) {
			case LABEL:
			case LOAD:
			case LOADX:
			case STORE:
			case STOREX:
			case PUSH:
			case POP:
			case CALL:
			case CALLR:
			case JUMP:
			case BRANCH:
			case RETURN:
			case JUMPR:
			case POOL:
			case SKIPPOOL:
				continue;
			default:
				break;
			}
			/* drop_frame_pointer() starts from this */
			if (c->kind == ADDSP && c->rd == FP)
				continue;
			if (!(c->def & c->live)
			    || (c->kind == MOV && c->rd == c->rm && !(c->def & c->live & FLAGS))
			    || (c->kind == SPADJ && c->imm == 0))
				delete(i);
		}
		if (!compact())
			break;
		changed = true;
	} while (1);
	return changed;
}

/* ---------- tests of bits ---------- */

/* The instruction that gives r its value at `at', or -1 if that is not in
 * this block. */
static int origin(int at, int r)
{
	while (--at >= 0 && code[at].kind != LABEL && !ends_block(&code[at]))
		if (code[at].def & BIT(r))
			return at;
	return -1;
}

/* Is r a constant at `at'? */
static bool constant_at(int at, int r, uint32_t *n)
{
	const struct insn *c;

	if ((at = origin(at, r)) < 0)
		return false;
	c = &code[at];
	switch (c->kind) {
	case MOVI:
		*n = c->imm;
		return true;
	case LDRC:
		*n = c->imm;
		return c->sym == NULL;
	case MOV:
		return constant_at(at, c->rm, n);
	case MVNS:
		if (!constant_at(at, c->rm, n))
			return false;
		*n = ~*n;
		return true;
	case SHIFTI:
		if (strcmp(c->name, "lsls") != 0 || !constant_at(at, c->rm, n))
			return false;
		*n <<= c->imm;
		return true;
	default:
		return false;
	}
}

/* The register that r is a copy of at `at', if it still has that value; or r. */
static int copied(int at, int r)
{
	int from = origin(at, r), i;

	if (from < 0 || code[from].kind != MOV || !low(code[from].rm))
		return r;
	for (i = from + 1; i < at; i++)
		if (code[i].def & BIT(code[from].rm))
			return r;
	return code[from].rm;
}

/* The branch that is the only one to use the result of a test at `at', if it
 * is an eq or ne; or -1. */
static int only_branch(int at)
{
	while (++at < ncode && code[at].kind != LABEL) {
		const struct insn *c = &code[at];

		if (c->kind == BRANCH)
			return c->cond < 2 && !(c->live & NZ) ? at : -1;
		if (ends_block(c) || ((c->use | c->def) & NZ))
			return -1;
	}
	return -1;
}

/* `ands' for the flags alone needs no copy of its operand: `tst' keeps it.
 * A shift can drop the other bits, and then the mask is not needed either. */
bool test_bits(void)
{
	bool changed = false;
	int i;

	liveness();
	for (i = 0; i < ncode; i++) {
		struct insn *c = &code[i];
		int from, mask, branch;
		uint32_t n;

		if (c->kind != ALU || strcmp(c->name, "ands") != 0
		    || (c->live & BIT(c->rd)) || !(c->live & NZ) || c->rd == c->rm)
			continue;
		from = c->rd;
		mask = c->rm;
		if (constant_at(i, from, &n)) {
			from = c->rm;
			mask = c->rd;
		} else if (!constant_at(i, mask, &n))
			n = 0;
		from = copied(i, from);
		branch = n && !(c->live & CV) ? only_branch(i) : -1;
		if (branch >= 0) {
			struct insn shift = new_insn(SHIFTI, c->rd, -1, from, 0);
			int bits = 0;

			while (!(n >> bits & 1))
				bits++;
			shift.name = "lsls";
			if (n == 1u << bits && bits < 31) {
				/* the bit becomes the sign: eq is pl, ne is mi */
				shift.imm = 31 - bits;
				code[branch].cond = code[branch].cond == 0 ? 5 : 4;
			} else if (bits == 0 && (n & (n + 1)) == 0 && n != ~0u) {
				while (n >> bits & 1)
					bits++;
				shift.imm = 32 - bits;
			} else if (bits > 0 && n == ~0u << bits) {
				shift.name = "lsrs";
				shift.imm = bits;
			}
			if (shift.imm) {
				shift.live = c->live;
				*c = shift;
				masks(c);
				masks(&code[branch]);
				changed = true;
				continue;
			}
		}
		mask = mask == c->rd ? copied(i, mask) : mask;
		if (from != c->rd && mask != c->rd) {
			unsigned live = c->live;

			*c = new_insn(CMPR, -1, from, mask, 0);
			c->name = "tst";
			c->live = live;
			masks(c);
			changed = true;
		}
	}
	return changed;
}

/* ---------- copies ---------- */

static void rename_register(struct insn *i, int from, int to)
{
	if (i->rd == from)
		i->rd = to;
	if (i->rn == from)
		i->rn = to;
	if (i->rm == from)
		i->rm = to;
}

/* MOV rd, rm ends the life of rm: it can be in rd from the start. */
static bool join_move(int at)
{
	const struct insn *move = &code[at];
	int from = move->rm, to = move->rd, i;

	if (!low(from) || !low(to) || from == to
	    || ((from == FP || to == FP) && !frame_dropped)
	    || move->live & BIT(from) || (move->setflags && move->live & NZ))
		return false;
	for (i = at - 1; i >= 0; i--) {
		const struct insn *c = &code[i];
		unsigned touched = c->use | c->def;

		switch (c->kind) {
		case LABEL:
		case CALL:
		case CALLR:
		case JUMP:
		case BRANCH:
		case RETURN:
		case JUMPR:
			return false;
		case PUSH:
		case POP:
			if (touched & (BIT(from) | BIT(to)))
				return false;
			continue;
		default:
			break;
		}
		if (touched & BIT(to)) {
			/* the first instruction may still use it */
			if (!(c->kill & BIT(from)) || c->use & BIT(from)
			    || c->def & BIT(to) || c->kind == STORE)
				return false;
		}
		if (c->kill & BIT(from) && !(c->use & BIT(from)))
			break;
	}
	if (i < 0)
		return false;
	/* the first one: only its result */
	code[i].rd = to;
	/* an addition to itself has a longer constant than one to another */
	if (code[i].kind == ADDI && code[i].rd != code[i].rn
	    && (code[i].imm < -7 || code[i].imm > 7)) {
		code[i].rd = from;
		return false;
	}
	for (i++; i < at; i++)
		rename_register(&code[i], from, to);
	delete(at);
	return true;
}

bool join_moves(void)
{
	bool changed = false;
	int i;

	for (i = 0; i < ncode; i++) {
		liveness();
		while (i < ncode && code[i].kind != MOV)
			i++;
		if (i < ncode && join_move(i)) {
			compact();
			changed = true;
			i--;
		}
	}
	return changed;
}

/* ---------- pushes ---------- */

static int highest(unsigned regs)
{
	int r = 15;

	while (!(regs & BIT(r)))
		r--;
	return r;
}

static int lowest(unsigned regs)
{
	int r = 0;

	while (!(regs & BIT(r)))
		r++;
	return r;
}

/* ADD SP after a call, then pushes for the next one: they can use the same
 * words. */
static bool reuse_arguments(int at)
{
	int size = code[at].imm, room = size, pushes = 0, regs = 0, i, r, j;

	if (code[at].kind != SPADJ || size <= 0)
		return false;
	for (i = at + 1; i < ncode && room > 0; i++) {
		const struct insn *c = &code[i];

		if (c->kind == PUSH) {
			pushes++;
			for (r = 0; r < 16; r++)
				if (c->regs & BIT(r)) {
					regs++;
					room -= 4;
				}
			if (c->regs & BIT(LR))
				return false;
		} else if (c->kind == LABEL || c->kind == BRANCH || ends_block(c)
			   || c->kind == CALLR || c->def & BIT(SP))
			return false;
		else if (c->kind == CALL) {
			/* only a helper with everything in registers */
			if (pushes || c->sp == UNKNOWN_SP || code[i + 1].sp != c->sp
			    || c->sym[0] != '.')
				return false;
		} else if (c->use & BIT(SP)
			   && ((c->kind != LOAD && c->kind != STORE && c->kind != ADDSP)
			       || c->imm + size > 1020))
			return false;
	}
	if (room != 0 || regs > pushes)
		return false;
	/* SP is lower by what has not been pushed yet */
	room = size;
	for (i = at + 1; room > 0; i++) {
		struct insn *c = &code[i];

		if (c->kind == PUSH) {
			for (r = 0; !(c->regs & BIT(r)); r++)
				;
			room -= 4;
			j = c->sp;
			*c = new_insn(STORE, r, SP, -1, room);
			c->name = "str";
			c->sp = j;
		} else if (c->use & BIT(SP) && c->kind != CALL)
			c->imm += room;
	}
	delete(at);
	return true;
}

bool join_stack(void)
{
	bool changed = false;
	int i;

	index_labels();
	stack_depth();
	for (i = 0; i + 1 < ncode; i++) {
		struct insn *a = &code[i], *b = a + 1;

		if (reuse_arguments(i)) {
			changed = true;
			continue;
		}

		if (a->kind == PUSH && b->kind == POP && a->regs == b->regs) {
			delete(i);
			delete(i + 1);
			i++;
			changed = true;
		} else if (a->kind == PUSH && b->kind == POP
			   && highest(a->regs) == lowest(a->regs)
			   && highest(b->regs) == lowest(b->regs)) {
			*b = new_insn(MOV, highest(b->regs), -1, highest(a->regs), 0);
			delete(i);
			changed = true;
		} else if ((a->kind == PUSH && b->kind == PUSH
			    && highest(b->regs) < lowest(a->regs))
			   || (a->kind == POP && b->kind == POP
			       && highest(a->regs) < lowest(b->regs))) {
			b->regs |= a->regs;
			delete(i);
			changed = true;
		} else if (a->kind == SPADJ && b->kind == SPADJ
			   && (a->imm < 0) == (b->imm < 0)
			   && abs(a->imm + b->imm) <= 508) {
			b->imm += a->imm;
			delete(i);
			changed = true;
		}
	}
	compact();
	index_labels();
	return changed;
}

/* Where the value of r that is pushed at `at' begins, if r is only used for
 * it: then it can be in another register. Or -1. */
static int only_pushed(int at, int r)
{
	if (code[at].live & BIT(r))
		return -1;
	while (--at >= 0) {
		const struct insn *c = &code[at];

		if (c->kind == LABEL || c->kind == BRANCH || c->kind == CALL
		    || c->kind == CALLR || ends_block(c))
			return -1;
		if (!((c->use | c->def) & BIT(r)))
			continue;
		if (c->kind == PUSH || c->kind == POP)
			return -1;
		if (c->kill & BIT(r) && !(c->use & BIT(r)))
			return at;
	}
	return -1;
}

/* A register for a value from `from' to the push at `to', between two others. */
static int free_between(int from, int to, int above, int below, unsigned not)
{
	int r, i;

	for (r = below - 1; r > above; r--) {
		if (r == 4 || r == 5 || r == FP || not & BIT(r) || code[from].live & BIT(r))
			continue;
		for (i = from; i <= to; i++)
			if ((code[i].use | code[i].def) & BIT(r))
				break;
		if (i > to)
			return r;
	}
	return -1;
}

/* Two pushes with the computation of the second value between them: push both
 * at the end. The register with the higher number goes to the higher address,
 * so the first value often has to be in another register. */
static bool delay_push(int at)
{
	unsigned regs = code[at].regs, changed = 0, taken = 0, all;
	int size = 0, next, top, below = 7, r, i;
	int start[8], to[8];

	if (code[at].kind != PUSH || regs & ~LOW)
		return false;
	for (r = 0; r < 8; r++)
		if (regs & BIT(r))
			size += 4;
	for (next = at + 1; next < ncode && code[next].kind != PUSH; next++) {
		const struct insn *c = &code[next];

		if (c->kind == LABEL || c->kind == BRANCH || c->kind == CALL
		    || c->kind == CALLR || ends_block(c) || c->def & BIT(SP))
			return false;
		if (c->use & BIT(SP)
		    && ((c->kind != LOAD && c->kind != STORE && c->kind != ADDSP)
			|| c->imm < size))
			return false;
		changed |= c->def;
	}
	if (next >= ncode || code[next].regs & ~LOW)
		return false;
	top = highest(code[next].regs);
	all = code[next].regs;
	for (r = 7; r >= 0; r--) {
		if (!(regs & BIT(r)))
			continue;
		start[r] = -1;
		to[r] = r;
		if (r <= top || r >= below || changed & BIT(r)) {
			if ((start[r] = only_pushed(at, r)) < 0)
				return false;
			to[r] = free_between(start[r], next, top, below, taken);
			if (to[r] < 0)
				return false;
		}
		below = to[r];
		taken |= BIT(below);
	}
	for (r = 7; r >= 0; r--)
		if (regs & BIT(r) && to[r] != r) {
			code[start[r]].rd = to[r];
			for (i = start[r] + 1; i < at; i++)
				rename_register(&code[i], r, to[r]);
		}
	for (i = at + 1; i < next; i++)
		if (code[i].use & BIT(SP))
			code[i].imm -= size;
	code[next].regs = all | taken;
	delete(at);
	return true;
}

bool delay_pushes(void)
{
	bool changed = false;
	int i;

	liveness();
	for (i = 0; i < ncode; i++)
		if (delay_push(i)) {
			compact();
			liveness();
			changed = true;
			i--;
		}
	return changed;
}

/* ---------- words that are next to each other ---------- */

/* Several loads or stores from an address that nobody needs after them, with
 * one instruction. An interrupt can make the processor start such an
 * instruction again, which matters for a register of a device; so only for
 * an address with a name. */
void join_words(void)
{
	int i, n, last, base;

	liveness();
	for (i = 0; i < ncode; i++) {
		struct insn *c = &code[i];
		unsigned regs = 0;

		if ((c->kind != LOAD && c->kind != STORE) || c->imm != 0 || !low(c->rn))
			continue;
		base = c->rn;
		last = -1;
		for (n = 0; i + n < ncode; n++) {
			const struct insn *w = &code[i + n];

			if (w->kind != c->kind || w->name[3] || w->rn != base
			    || w->imm != 4 * n || w->rd <= last || w->rd == base || !low(w->rd))
				break;
			last = w->rd;
			regs |= BIT(last);
		}
		if (n < 2 || code[i + n - 1].live & BIT(base))
			continue;
		last = origin(i, base);
		if (last < 0 || code[last].kind != LDRC || !code[last].sym)
			continue;
		last = c->kind == LOAD ? LOADM : STOREM;
		*c = new_insn(last, -1, base, -1, 0);
		c->regs = regs;
		masks(c);
		c->live = code[i + n - 1].live;
		while (--n > 0)
			delete(i + n);
	}
	compact();
}

/* ---------- constants ---------- */

/* A constant from -255 to -1 takes two instructions. If only one addition or
 * comparison needs it, that one can use the positive value: x + -n and x - n
 * set the same flags, and so do cmp x, -n and x + n. */
void use_negatives(void)
{
	int i;

	liveness();
	for (i = 0; i < ncode; i++) {
		int k = code[i].rd, n, x, j;
		struct insn u;

		if (code[i].kind != LDRC || code[i].sym
		    || code[i].imm < -255 || code[i].imm > -1)
			continue;
		n = -code[i].imm;
		for (j = i + 1; j < ncode; j++)
			if (code[j].kind == LABEL || code[j].kind == BRANCH
			    || ends_block(&code[j]) || (code[j].use | code[j].def) & BIT(k))
				break;
		if (j >= ncode || code[j].kind == LABEL || code[j].kind == BRANCH)
			continue;
		u = code[j];
		if (u.live & BIT(k) && !(u.def & BIT(k)))
			continue;
		if (u.kind == ADD3) {
			x = u.rn == k ? u.rm : u.rn;
			if (x == k)
				continue;
			if (u.rd != x && n > 7) {
				code[j] = new_insn(ADDI, u.rd, u.rd, -1, -n);
				insert(j, new_insn(MOV, u.rd, -1, x, 0));
			} else
				code[j] = new_insn(ADDI, u.rd, x, -1, -n);
			delete(i);
		} else if (u.kind == CMPR && !strcmp(u.name, "cmp") && u.rm == k
			   && u.rn != k && low(u.rn)) {
			x = u.rn;
			if (n <= 7)
				code[j] = new_insn(ADDI, k, x, -1, n);
			else if (!(u.live & BIT(x)))
				code[j] = new_insn(ADDI, x, x, -1, n);
			else {
				code[i].imm = n;
				code[j].name = "cmn";
				continue;
			}
			delete(i);
		}
	}
	compact();
}

/* From two instructions if the flags are free, instead of six bytes. */
void choose_constants(void)
{
	int i;

	liveness();
	for (i = 0; i < ncode; i++) {
		struct insn c = code[i], second;
		uint32_t n = (uint32_t)c.imm;
		int shift = 0;

		if (c.kind != LDRC || c.sym || c.live & FLAGS)
			continue;
		if (n <= 255) {
			code[i] = new_insn(MOVI, c.rd, -1, -1, c.imm);
			code[i].live = c.live;
			continue;
		}
		while (!(n >> shift & 1))
			shift++;
		if (n >> shift <= 255) {
			second = new_insn(SHIFTI, c.rd, -1, c.rd, shift);
			second.name = "lsls";
			n >>= shift;
		} else if (~n <= 255) {
			second = new_insn(MVNS, c.rd, -1, c.rd, 0);
			n = ~n;
		} else if (n <= 510) {
			second = new_insn(ADDI, c.rd, c.rd, -1, (int32_t)n - 255);
			n = 255;
		} else
			continue;
		second.live = c.live;
		code[i] = new_insn(MOVI, c.rd, -1, -1, (int32_t)n);
		code[i].live = c.live | BIT(c.rd);
		insert(++i, second);
	}
}
