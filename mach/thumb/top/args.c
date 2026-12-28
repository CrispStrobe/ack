/* Arguments in registers, for calls of a function in the same file.
 *
 * A function _f takes its arguments from the stack. If a call in this file can
 * use it, it also has the entry .r__f, which takes them in R0 to R3:
 *
 *	_f:	ldr r1, [sp]
 *		ldr r0, [sp, #4]
 *	.r__f:	...
 *
 * Each one is in the register that the function would load it into first.
 * All others use _f: other files, calls through a pointer, assembly. So this
 * changes nothing that they can see. A private function that only has calls to
 * .r__f has no other entry.
 *
 * The number of arguments is what the function uses. A call with less than that
 * on the stack is left as it is. */
#include <stdlib.h>
#include <string.h>
#include "thumb.h"

enum { WORDS = 4, FIRST = 8 };		/* the first argument is [FP, #8] */

/* The offset from FP of a load or store in the stack. */
static int from_fp(const struct insn *c)
{
	return c->rn == FP ? c->imm : c->imm + c->sp;
}

static bool in_stack(const struct insn *c)
{
	return (c->kind == LOAD || c->kind == STORE) && (c->rn == FP || c->rn == SP);
}

/* The registers for the arguments. */
static void choose_registers(int words, int *place)
{
	unsigned taken = 0, touched = 0;
	int i, k, r;

	for (k = 0; k < words; k++)
		place[k] = -1;
	for (i = 3 + saved_size / 4 - !(locals_size + spills_size + saved_size); i < ncode; i++) {
		const struct insn *c = &code[i];

		if (c->kind == LABEL || c->kind == BRANCH || ends_block(c))
			break;
		if (c->kind == LOAD && in_stack(c) && from_fp(c) >= FIRST) {
			k = (from_fp(c) - FIRST) / 4;
			if (place[k] < 0 && c->rd < WORDS && !((taken | touched) & BIT(c->rd))) {
				place[k] = c->rd;
				taken |= BIT(c->rd);
			}
		}
		touched |= c->def;
	}
	for (k = 0; k < words; k++)
		if (place[k] < 0) {
			/* the one that is likely to stay as it is for longest */
			for (r = WORDS - 1; taken & BIT(r); r--)
				;
			place[k] = r;
			taken |= BIT(r);
		}
}

/* How many words of arguments does this function use? 0 if it uses none, more
 * than four, or needs them in memory. place: the register for each. */
int argument_words(int *place)
{
	int i, words = 0, frame = locals_size + spills_size + saved_size;
	int low = -(locals_size + spills_size), largest_shifted = 0;

	index_labels();
	stack_depth();
	if (ncode < 3 || code[0].kind != PUSH || code[0].regs != (BIT(FP) | BIT(LR))
	    || code[1].kind != ADDSP || code[1].rd != FP || code[1].imm != 0
	    || locals_size % 4 || spills_size % 4 || saved_size % 4
	    || frame > 508 - 4 * WORDS)
		return 0;
	if (frame && (code[2].kind != SPADJ || code[2].imm != -frame))
		return 0;
	/* the registers that it saves */
	for (i = 0; i < saved_size / 4; i++)
		if (3 + i >= ncode || code[3 + i].kind != STORE || code[3 + i].rn != SP
		    || code[3 + i].imm != 4 * i)
			return 0;
	for (i = 2; i < ncode; i++) {
		const struct insn *c = &code[i];
		int offset;

		if ((c->kind == LABEL && labels[c->label].entry) || c->kind == JUMPR
		    || c->sp == UNKNOWN_SP || c->def & BIT(FP)
		    || (c->kind == CALL && strstr(c->sym, "setjmp")))
			return 0;
		if (in_stack(c)) {
			offset = from_fp(c);
			if (offset < 0) {
				if (c->rn == SP && offset >= low && c->imm > largest_shifted)
					largest_shifted = c->imm;
				continue;
			}
			if (offset < FIRST || offset % 4 || offset >= FIRST + 4 * WORDS
			    || (c->kind == STORE && c->name[3])
			    || (unsigned)(low + (offset - FIRST) - c->sp) > 1020)
				return 0;
			if (words < (offset - FIRST) / 4 + 1)
				words = (offset - FIRST) / 4 + 1;
			continue;
		}
		if (c->kind == ADDSP || (c->kind == ADDI && c->rn == FP)) {
			offset = c->kind == ADDSP ? c->sp + c->imm : c->imm;
			if (offset >= 0)
				return 0;
			if (c->kind == ADDSP && offset >= low && c->imm > largest_shifted)
				largest_shifted = c->imm;
			continue;
		}
		if (c->kind == SPADJ || c->kind == PUSH || c->kind == POP || c->kind == CALL
		    || c->kind == CALLR || c->kind == RETURN
		    || (c->kind == MOV && c->rd == SP && c->rm == FP))
			continue;
		if ((c->use | c->def) & (BIT(FP) | BIT(SP)))
			return 0;
	}
	/* take_arguments shifts these accesses by the actual spill area. */
	if (largest_shifted > 1020 - 4 * words)
		return 0;
	choose_registers(words, place);
	return words;
}

static const char *extension(const char *load)
{
	if (load[3] == 's')
		return load[4] == 'b' ? "sxtb" : "sxth";
	return load[3] == 'b' ? "uxtb" : "uxth";
}

/* The function finds its arguments in registers now. They get a place in the
 * spill area: the other steps know what to do with that. */
void take_arguments(int words, const int *place)
{
	int bytes = 4 * words, low = -(locals_size + spills_size), i, at;
	int frame = locals_size + spills_size + saved_size;

	stack_depth();
	for (i = 2; i < ncode; i++) {
		struct insn *c = &code[i];
		int offset;

		if (c->kind == ADDSP && c->sp + c->imm >= low)
			c->imm += bytes;
		if (!in_stack(c))
			continue;
		offset = from_fp(c);
		if (offset >= FIRST) {
			struct insn extend = new_insn(EXTEND, c->rd, -1, c->rd, 0);
			bool part = c->name[3];

			if (part)
				extend.name = extension(c->name);
			c->rn = SP;
			c->imm = low + (offset - FIRST) - c->sp;
			if (part) {
				c->name = "ldr";
				insert(++i, extend);
			}
		} else if (c->rn == SP && offset >= low)
			c->imm += bytes;
	}
	for (i = 3; i < ncode; i++)
		if (code[i].kind == RETURN
		    && !(code[i - 1].kind == MOV && code[i - 1].rd == SP))
			insert(i++, new_insn(MOV, SP, -1, FP, 0));
	if (frame)
		code[2].imm -= bytes;
	else
		insert(2, new_insn(SPADJ, SP, -1, -1, -bytes));
	at = 3 + saved_size / 4;
	for (i = 0; i < words; i++) {
		struct insn store = new_insn(STORE, place[i], SP, -1, saved_size + 4 * i);

		store.name = "str";
		insert(at + i, store);
	}
	spills_size += bytes;
	index_labels();
	stack_depth();
}

/* Each word that is pushed has its own PUSH. */
static void single_pushes(void)
{
	int i, r;

	for (i = 1; i < ncode; i++) {
		unsigned regs = code[i].regs;

		if (code[i].kind != PUSH || regs & ~LOW || !(regs & (regs - 1)))
			continue;
		/* the lowest register has the lowest address */
		delete(i);
		for (r = 7; r >= 0; r--)
			if (regs & BIT(r)) {
				struct insn push = new_insn(PUSH, -1, -1, -1, 0);

				push.regs = BIT(r);
				insert(++i, push);
			}
	}
	compact();
}

/* Do lines from to to - 1 use or change these registers? */
static bool touched(int from, int to, unsigned use, unsigned def)
{
	for (; from < to; from++)
		if (code[from].use & use || code[from].def & def)
			return true;
	return false;
}

/* The PUSH for the word at this offset, that the call at the end of the block
 * finds there; or -1. */
static int push_of(int call, int offset)
{
	int i;

	for (i = call - 1; i > 1; i--) {
		const struct insn *c = &code[i];

		if (c->kind == LABEL || c->kind == BRANCH || ends_block(c)
		    || c->sp == UNKNOWN_SP)
			return -1;
		if (c->kind == PUSH && c->sp - 4 == offset)
			return i;
		if (c->sp > offset)
			return -1;
		if (in_stack(c) && from_fp(c) >= offset && from_fp(c) < offset + 4)
			return -1;
		/* the address of something that has been pushed */
		if (c->kind == ADDSP
		    && c->sp + c->imm < -(locals_size + spills_size + saved_size))
			return -1;
	}
	return -1;
}

static void move(int at, int to, int from)
{
	struct insn m = new_insn(MOV, to, -1, from, 0);

	masks(&m);
	insert(at, m);
}

/* Put the word that is pushed at line p into register k instead. *call is the
 * line of the call. */
static bool pushed_to_register(int p, int k, int *call)
{
	int r, t, i, offset = code[p].sp - 4;

	for (r = 0; !(code[p].regs & BIT(r)); r++)
		;
	if (r == k ? !touched(p + 1, *call, 0, BIT(k))
	    : !touched(p + 1, *call, BIT(k), BIT(k)))
		code[p] = new_insn(MOV, k, -1, r, 0);
	else if (!touched(p + 1, *call, 0, BIT(r))) {
		move((*call)++, k, r);
		code[p] = new_insn(MOV, r, -1, r, 0);
	} else {
		static const int free[] = { 3, 2, 1, 6, -1 };

		for (t = 0; free[t] >= 0; t++)
			if (free[t] != k && !(code[*call].use & BIT(free[t]))
			    && !touched(p + 1, *call, BIT(free[t]), BIT(free[t])))
				break;
		if (free[t] < 0)
			return false;
		move((*call)++, k, free[t]);
		code[p] = new_insn(MOV, free[t], -1, r, 0);
	}
	masks(&code[p]);
	for (i = p + 1; i < *call; i++) {
		struct insn *c = &code[i];

		if ((c->kind == ADDSP || (in_stack(c) && c->rn == SP))
		    && c->sp + c->imm > offset)
			c->imm -= 4;
	}
	index_labels();
	stack_depth();
	return true;
}

/* Is this a call that drops at least so many words? */
bool call_drops(int i, int words)
{
	return code[i].kind == CALL && i + 1 < ncode && code[i + 1].kind == SPADJ
		&& code[i + 1].imm >= 4 * words;
}

/* Use the other entry of functions in this file. */
void pass_arguments(void)
{
	int i, k, words;

	single_pushes();
	index_labels();
	stack_depth();
	for (i = 2; i < ncode; i++) {
		const char *entry;
		const int *place;
		unsigned regs = 0;

		if (code[i].kind != CALL || !(words = register_entry(code[i].sym, &entry, &place))
		    || !call_drops(i, words) || code[i].sp == UNKNOWN_SP)
			continue;
		code[i].sym = entry;
		for (k = 0; k < words; k++)
			regs |= BIT(place[k]);
		code[i].imm = regs;
		code[i + 1].imm -= 4 * words;
		masks(&code[i]);
		for (k = 0; k < words; k++) {
			int p = push_of(i, code[i].sp);

			if (p < 0 || !pushed_to_register(p, place[k], &i))
				break;
		}
		for (; k < words; k++) {
			struct insn pop = new_insn(POP, -1, -1, -1, 0);

			pop.regs = BIT(place[k]);
			insert(i++, pop);
		}
		index_labels();
		stack_depth();
	}
}
