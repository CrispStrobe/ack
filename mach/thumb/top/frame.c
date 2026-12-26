/* The stack frame: spilled registers, and a function without frame pointer. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "thumb.h"

int locals_size, spills_size, saved_size;

/* ---------- spilled registers ---------- */

/* Only the code generator knows of a spill slot. So its loads and stores can
 * go, which is not so for the variables of the program. */

enum { SLOTS = 64 };

/* The slot of a load or store, or -1. */
static int slot(const struct insn *i)
{
	int offset;

	if ((i->kind != LOAD && i->kind != STORE) || i->rn != SP || i->name[3])
		return -1;
	offset = i->sp + i->imm + locals_size + spills_size;
	if (offset < 0 || offset >= spills_size || offset / 4 >= SLOTS)
		return -1;
	return offset / 4;
}

static bool slots_known(void)
{
	int i;

	if (spills_size <= 0 || locals_size % 4)
		return false;
	for (i = 0; i < ncode; i++) {
		const struct insn *c = &code[i];
		int offset;

		if (c->kind == LABEL && labels[c->label].entry)
			return false;
		if (c->kind == JUMPR)
			return false;
		/* before the frame pointer is set there are no slots */
		if (c->sp == UNKNOWN_SP) {
			if (i > 1)
				return false;
			continue;
		}
		/* the address of a slot in a register */
		if (c->kind == ADDSP && c->rd != FP) {
			offset = c->sp + c->imm;
			if (offset < -locals_size && offset >= -locals_size - spills_size)
				return false;
		}
		if (c->use & BIT(FP)) {
			if (c->kind == PUSH || c->kind == RETURN)
				continue;
			if (c->kind == MOV && c->rd == SP && c->rm == FP)
				continue;
			if ((c->kind == LOAD || c->kind == STORE) && c->rn == FP && c->imm >= 0)
				continue;
			return false;
		}
	}
	return true;
}

/* For each slot, the registers with the same content. */
struct slots
{
	unsigned holds[SLOTS];
};

/* What an instruction changes in this. */
static void follow(struct slots *h, const struct insn *c)
{
	int s = slot(c), i;

	if (s >= 0 && c->kind == STORE) {
		h->holds[s] = (h->holds[s] & BIT(c->rd)) ? h->holds[s] : BIT(c->rd);
		return;
	}
	/* a load of what is there already changes nothing */
	if (s >= 0 && h->holds[s] & BIT(c->rd))
		return;
	for (i = 0; i < SLOTS; i++) {
		bool copied = c->kind == MOV && c->rd != SP && h->holds[i] & BIT(c->rm);

		h->holds[i] &= ~c->def;
		if (copied)
			h->holds[i] |= BIT(c->rd);
	}
	if (s >= 0)
		h->holds[s] |= BIT(c->rd);
}

/* What is so here is so there, or it is not known there. */
static bool meet(struct slots *there, const struct slots *here)
{
	bool changed = false;
	int i;

	for (i = 0; i < SLOTS; i++)
		if (there->holds[i] & ~here->holds[i]) {
			there->holds[i] &= here->holds[i];
			changed = true;
		}
	return changed;
}

static bool reuse_slots(void)
{
	struct slots *in = malloc((nlabels + 1) * sizeof *in), here;
	bool changed = false, again, last = false;
	int i, s, r;

	if (!in)
		abort();
	memset(in, 0xff, (nlabels + 1) * sizeof *in);
	do {
		again = false;
		memset(&here, 0, sizeof here);
		for (i = 0; i < ncode; i++) {
			struct insn *c = &code[i];

			if (c->kind == LABEL) {
				again |= meet(&in[c->label], &here);
				here = in[c->label];
				continue;
			}
			s = slot(c);
			if (last && s >= 0 && here.holds[s] & BIT(c->rd)) {
				delete(i);
				changed = true;
				continue;
			}
			if (last && s >= 0 && c->kind == LOAD && here.holds[s] & 0x7fff) {
				struct insn move;

				for (r = 0; !(here.holds[s] & BIT(r)); r++)
					;
				move = new_insn(MOV, c->rd, -1, r, 0);
				move.sp = c->sp;
				*c = move;
				changed = true;
			}
			follow(&here, c);
			if (c->kind == JUMP || c->kind == BRANCH)
				again |= meet(&in[c->label], &here);
			/* nothing comes from here to the next label */
			if (ends_block(c))
				memset(&here, 0xff, sizeof here);
		}
		if (last)
			break;
		last = !again;
	} while (1);
	compact();
	free(in);
	return changed;
}

static bool drop_stores(void)
{
	uint64_t *in = calloc(nlabels + 1, sizeof *in);
	bool again, changed = false;
	int i;

	if (!in)
		abort();
	index_labels();
	do {
		uint64_t live = 0;

		again = false;
		for (i = ncode - 1; i >= 0; i--) {
			struct insn *c = &code[i];
			int s = slot(c);

			if (c->kind == JUMP)
				live = in[c->label];
			else if (c->kind == BRANCH)
				live |= in[c->label];
			else if (ends_block(c))
				live = 0;
			else if (s >= 0 && c->kind == LOAD)
				live |= (uint64_t)1 << s;
			else if (s >= 0)
				live &= ~((uint64_t)1 << s);
			else if (c->kind == LABEL && in[c->label] != live) {
				in[c->label] = live;
				again = true;
			}
		}
	} while (again);
	/* once more, now all is known */
	{
		uint64_t live = 0;

		for (i = ncode - 1; i >= 0; i--) {
			struct insn *c = &code[i];
			int s = slot(c);

			if (c->kind == JUMP)
				live = in[c->label];
			else if (c->kind == BRANCH)
				live |= in[c->label];
			else if (ends_block(c))
				live = 0;
			else if (s >= 0 && c->kind == LOAD)
				live |= (uint64_t)1 << s;
			else if (s >= 0) {
				if (!(live >> s & 1)) {
					delete(i);
					changed = true;
				}
				live &= ~((uint64_t)1 << s);
			}
		}
	}
	compact();
	free(in);
	return changed;
}

bool improve_slots(void)
{
	bool changed;

	index_labels();
	stack_depth();
	if (!slots_known())
		return false;
	changed = reuse_slots();
	changed |= drop_stores();
	index_labels();
	return changed;
}

/* ---------- registers that are only saved for a moment ---------- */

/* PUSH {r}, something else, POP {r} */
bool drop_saves(void)
{
	bool changed = false;
	int i, j, k;

	for (i = 0; i < ncode; i++) {
		unsigned regs = code[i].regs;
		int bytes = 0;

		if (code[i].kind != PUSH || regs & BIT(LR) || deleted(i))
			continue;
		for (k = 0; k < 8; k++)
			if (regs & BIT(k))
				bytes += 4;
		for (j = i + 1; j < ncode; j++) {
			const struct insn *c = &code[j];

			if (c->kind == POP || c->def & (regs | BIT(SP)))
				break;
			if (c->kind == LABEL || c->kind == CALL || c->kind == CALLR
			    || c->kind == BRANCH || ends_block(c))
				break;
			/* what is pushed is only for the POP */
			if (c->use & BIT(SP)
			    && ((c->kind != LOAD && c->kind != STORE && c->kind != ADDSP)
				|| c->imm < bytes))
				break;
		}
		if (j == ncode || code[j].kind != POP || code[j].regs != regs)
			continue;
		for (k = i + 1; k < j; k++)
			if (code[k].use & BIT(SP))
				code[k].imm -= bytes;
		delete(i);
		delete(j);
		changed = true;
	}
	compact();
	index_labels();
	return changed;
}

/* ---------- the frame pointer ---------- */

/* What mcg writes:
 *	push {r7, lr}; add r7, sp, #0; sub sp, #frame
 *	str r4, [sp]; str r5, [sp, #4]
 *	...
 *	ldr r4, [sp]; ldr r5, [sp, #4]; mov sp, r7; pop {r7, pc}
 * becomes
 *	push {r4, r5, lr}; sub sp, #frame-8
 *	...
 *	add sp, #frame-8; pop {r4, r5, pc}
 * if everything on the stack can be reached from SP. */

/* An address that was at offset from FP: how far from the new SP is it? The
 * parameters are 8 above FP, the locals below it, then the saved registers
 * and what has been pushed since. The saved registers go above the locals. */
static int moved(int offset, int sp, int frame, int saved, int pushed)
{
	if (offset < -frame)
		return offset - sp;
	if (offset < -frame + saved || (offset >= 0 && offset < 8))
		return -1;
	if (offset < 0)
		return offset - (sp + saved);
	return offset - 8 + pushed - (sp + saved);
}

static bool saves(int i, int r, int n, enum kind kind)
{
	return i < ncode && code[i].kind == kind && code[i].rn == SP
		&& code[i].rd == r && code[i].imm == 4 * n && !code[i].name[3];
}

bool frame_dropped;

/* The word of the spill area that is used most, as an offset from FP: R7 can
 * have it instead. 0 if that is not worth it: one more register to save takes
 * two cycles in each call, and a load or store one more than a copy. */
static int busiest_spill(int start)
{
	int low_end = -(locals_size + spills_size), best = 0, most = 2, at, i;

	for (i = start; i < ncode; i++) {
		const struct insn *c = &code[i];
		int offset = c->kind == ADDSP ? c->sp + c->imm : c->imm;

		/* the address of a spill: anything can use it */
		if ((c->kind == ADDSP || (c->kind == ADDI && c->rn == FP))
		    && offset < -locals_size + 4 && offset > low_end - 4)
			return 0;
	}
	for (at = low_end; at < -locals_size; at += 4) {
		int n = 0;

		for (i = start; i < ncode; i++) {
			const struct insn *c = &code[i];

			if ((c->kind == LOAD || c->kind == STORE)
			    && ((c->rn == FP && c->imm == at)
				|| (c->rn == SP && c->imm + c->sp == at)))
				n++;
		}
		if (n > most) {
			most = n;
			best = at;
		}
	}
	return best;
}

/* The words of the frame that nothing uses, from its lowest one up. */
static bool unused[508 / 4];

/* How many of them are below this offset from FP? */
static int unused_below(int offset, int low_end)
{
	int at, n = 0;

	for (at = low_end; at < offset && at < 0; at += 4)
		n += unused[(at - low_end) / 4];
	return n;
}

/* The offset from FP of what a load, a store or an address needs. */
static int from_fp(const struct insn *c)
{
	return c->rn == FP ? c->imm : c->imm + c->sp;
}

/* Find them. The word that goes to R7 is one of them. */
static void find_unused(int start, int frame, int saved, int spill)
{
	int low_end = -(locals_size + spills_size), i;

	memset(unused, 0, sizeof unused);
	if (locals_size % 4 || spills_size % 4 || frame + low_end != saved)
		return;
	for (i = 0; i < -low_end / 4; i++)
		unused[i] = true;
	for (i = start; i < ncode; i++) {
		const struct insn *c = &code[i];
		int offset;

		if (c->kind != ADDSP && !(c->kind == ADDI && c->rn == FP)
		    && !((c->kind == LOAD || c->kind == STORE)
			&& (c->rn == FP || c->rn == SP)))
			continue;
		offset = from_fp(c);
		if (offset < low_end || offset >= 8)
			continue;
		if (c->kind == LOAD || c->kind == STORE) {
			if (offset < 0 && !(spill && offset == spill))
				unused[(offset - low_end) / 4] = false;
			continue;
		}
		/* An address: any of the variables can be used with it. It can be
		 * that of the word after them, too. */
		memset(unused + (offset < -locals_size ? 0 : spills_size / 4), 0,
			sizeof unused - (offset < -locals_size ? 0 : spills_size / 4));
	}
}

bool drop_frame_pointer(void)
{
	int saved = 0, restored = 0, start, pushed, spill, i, n, frame, low_end, useless;
	int order[2];			/* the registers that it saves */
	unsigned regs = 0;
	bool leaf = true;

	liveness();
	stack_depth();
	if (ncode < 3 || code[0].kind != PUSH || code[0].regs != (BIT(FP) | BIT(LR))
	    || code[1].kind != ADDSP || code[1].rd != FP || code[1].imm != 0)
		return false;
	start = 2;
	frame = 0;
	if (code[2].kind == SPADJ && code[2].imm < 0) {
		frame = -code[2].imm;
		start = 3;
		/* R4 and R5, in any order */
		while (saved < 2) {
			int r = saves(start + saved, 4, saved, STORE) ? 4 : 5;

			if (regs & BIT(r) || !saves(start + saved, r, saved, STORE))
				break;
			regs |= BIT(r);
			order[saved++] = r;
		}
		if (saved == 0 && (saves(start, 4, 1, STORE) || saves(start, 5, 1, STORE)))
			return false;
	}
	if (saved * 4 != saved_size || frame > 508)
		return false;
	start += saved;

	for (i = start; i < ncode; i++) {
		struct insn *c = &code[i];

		if (c->kind == CALL || c->kind == CALLR || (c->use | c->def) & BIT(LR))
			leaf = false;
	}
	/* a long function can have BL as a jump: 6 bytes with a constant */
	if (ncode > 300)
		leaf = false;
	pushed = 4 * (saved + !leaf);

	for (i = start; i < ncode; i++) {
		struct insn *c = &code[i];
		int offset;

		if ((c->kind == LABEL && labels[c->label].entry) || c->kind == JUMPR
		    || c->sp == UNKNOWN_SP)
			return false;
		if (c->kind == MOV && c->rd == SP) {
			if (c->rm != FP || i + 1 >= ncode || code[i + 1].kind != RETURN
			    || c->sp < -508)
				return false;
			continue;
		}
		if (c->kind == RETURN) {
			if (c->regs != (BIT(FP) | BIT(PC)) || c->sp != 0)
				return false;
			/* the registers come from the bottom of the frame */
			n = i - 1;
			if (code[n].kind == MOV && code[n].rd == SP)
				n--;
			else if (frame)
				return false;
			if (n - saved + 1 < start)
				return false;
			for (offset = 0; offset < saved; offset++)
				if (!saves(n - saved + 1 + offset, order[offset],
					   offset, LOAD))
					return false;
			if (saved && code[n].sp != -frame)
				return false;
			restored -= saved;
			continue;
		}
		if (c->def & BIT(FP) || c->sp > -frame)
			return false;
		if (restored < saved && c->sp == -frame
		    && saves(i, order[restored], restored, LOAD)) {
			restored++;
			continue;
		}
		if ((c->kind == LOAD || c->kind == STORE) && (c->rn == FP || c->rn == SP)) {
			offset = c->rn == FP ? c->imm : c->imm + c->sp;
			if (c->name[3] || c->rd == FP)
				return false;
		} else if (c->kind == ADDSP)
			offset = c->sp + c->imm;
		else if (c->kind == ADDI && c->rn == FP && !(c->live & FLAGS))
			offset = c->imm & ~3;
		else if (c->kind == SPADJ || c->kind == PUSH || c->kind == POP) {
			if (c->regs & BIT(FP))
				return false;
			continue;
		} else if (c->use & (BIT(FP) | BIT(SP))
			   && c->kind != CALL && c->kind != CALLR)
			return false;
		else
			continue;
		n = moved(offset, c->sp, frame, 4 * saved, pushed);
		/* one register more can come between */
		if (n < 0 || n > 1016 || n % 4)
			return false;
	}

	if (restored)
		return false;

	/* now for good */
	frame_dropped = true;
	spill = pushed ? busiest_spill(start) : 0;
	if (spill) {
		regs |= BIT(FP);
		pushed += 4;
	}
	find_unused(start, frame, 4 * saved, spill);
	low_end = -(locals_size + spills_size);
	useless = 4 * unused_below(0, low_end);
	for (i = start; i < ncode; i++) {
		struct insn *c = &code[i];

		if (c->kind == RETURN) {
			int bytes = 0, last;

			n = i - 1;
			last = n - saved;
			if (code[n].kind == MOV && code[n].rd == SP)
				last--;
			if (code[n].kind == MOV && code[n].rd == SP) {
				bytes = -code[n].sp - 4 * saved - useless;
				code[n] = new_insn(SPADJ, SP, -1, -1, bytes);
				if (bytes == 0)
					delete(n);
				n--;
			}
			for (; n > last; n--)
				delete(n);
			if (leaf) {
				if (saved) {
					struct insn pop = new_insn(POP, -1, -1, -1, 0);

					pop.regs = regs;
					masks(&pop);
					*c = pop;
					insert(i + 1, new_insn(JUMPR, -1, -1, LR, 0));
					i++;
				} else
					*c = new_insn(JUMPR, -1, -1, LR, 0);
			} else
				c->regs = regs | BIT(PC);
			continue;
		}
		if (c->kind == ADDI && c->rn == FP) {
			int rest = c->imm & 3, r = c->rd;
			struct insn a = new_insn(ADDSP, r, -1, -1, 0);

			a.imm = moved(c->imm & ~3, c->sp, frame, 4 * saved, pushed);
			a.imm -= 4 * unused_below(c->imm & ~3, low_end);
			a.sp = c->sp;
			*c = a;
			if (rest)
				insert(++i, new_insn(ADDI, r, r, -1, rest));
			continue;
		}
		if (((c->kind == LOAD || c->kind == STORE) && (c->rn == FP || c->rn == SP))
		    || c->kind == ADDSP) {
			int offset = from_fp(c);

			if (spill && offset == spill && c->kind != ADDSP) {
				*c = c->kind == LOAD ? new_insn(MOV, c->rd, -1, FP, 0)
					: new_insn(MOV, FP, -1, c->rd, 0);
				continue;
			}
			c->imm = moved(offset, c->sp, frame, 4 * saved, pushed);
			c->imm -= 4 * unused_below(offset, low_end);
			if (c->kind != ADDSP)
				c->rn = SP;
		}
	}
	/* the start */
	code[0].regs = regs | (leaf ? 0 : BIT(LR));
	if (!code[0].regs)
		delete(0);
	delete(1);
	if (frame) {
		code[2].imm = -(frame - 4 * saved - useless);
		if (code[2].imm == 0)
			delete(2);
		for (i = 3; i < start; i++)
			delete(i);
	}
	compact();
	index_labels();
	return true;
}
