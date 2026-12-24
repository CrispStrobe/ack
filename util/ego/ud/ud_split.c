/* Copyright (c) 2026 the ACK contributors. See the file "Copyright". */

/* S P L I T   D O U B L E - W O R D   V A R I A B L E S
 *
 * No register holds a double-word integer on a machine with single-word
 * registers, so such a variable stays in memory. If its address is never
 * taken, its two words can be treated as separate variables:
 *
 *	LDL x	->	LOL x+ws, LOL x
 *	SDL x	->	STL x, STL x+ws
 *
 * This leaves the stack exactly as before. The words then take part in
 * value propagation and register allocation like any other variable.
 */

#include "warnings.h"
#include <em_spec.h>
#include <em_mnem.h>
#include <em_pseu.h>
#include <em_mes.h>
#include <em_reg.h>
#include "ego/share/types.h"
#include "ego/share/debug.h"
#include "ego/share/global.h"
#include "ego/share/alloc.h"
#include "ego/share/utils.h"
#include "ud_split.h"

typedef struct pair* pair_p;

struct pair
{
	pair_p next;
	line_p mes; /* its register message */
	offset off;
	bool ok;
};

static pair_p find_pair(pair_p pairs, offset off, offset size)
{
	/* Find a pair that overlaps with the bytes off .. off+size-1 */

	while (pairs != (pair_p)0 && (off + size <= pairs->off || pairs->off + 2 * ws <= off))
		pairs = pairs->next;
	return pairs;
}

static void reject(pair_p pairs, offset off, offset size)
{
	while ((pairs = find_pair(pairs, off, size)) != (pair_p)0)
	{
		pairs->ok = false;
		pairs = pairs->next;
	}
}

static pair_p collect_pairs(proc_p p)
{
	pair_p pairs = (pair_p)0, new;
	bblock_p b;
	line_p l;
	arg_p arg;

	for (b = p->p_start; b != (bblock_p)0; b = b->b_next)
	{
		for (l = b->b_start; l != (line_p)0; l = l->l_next)
		{
			if (INSTR(l) != ps_mes)
				continue;
			arg = ARG(l);
			if (aoff(arg, 0) != ms_reg || arg->a_next == (arg_p)0)
				continue;
			if (aoff(arg, 2) != 2 * ws || aoff(arg, 3) == reg_float)
				continue;
			new = (pair_p)newcore(sizeof(struct pair));
			new->mes = l;
			new->off = aoff(arg, 1);
			/* Two messages about the same bytes: leave them alone. */
			new->ok = find_pair(pairs, new->off, (offset)2 * ws) == (pair_p)0;
			if (!new->ok)
				reject(pairs, new->off, (offset)2 * ws);
			new->next = pairs;
			pairs = new;
		}
	}
	return pairs;
}

static void check_uses(proc_p p, pair_p pairs)
{
	/* Reject the pairs that are not only used as a whole or by word. */

	bblock_p b;
	line_p l;
	pair_p pair;
	offset off;

	for (b = p->p_start; b != (bblock_p)0; b = b->b_next)
	{
		for (l = b->b_start; l != (line_p)0; l = l->l_next)
		{
			switch (INSTR(l))
			{
				case op_lal:
					reject(pairs, off_set(l), (offset)1);
					break;
				case op_ldl:
				case op_sdl:
					off = off_set(l);
					pair = find_pair(pairs, off, (offset)2 * ws);
					if (pair != (pair_p)0
					    && (pair->off != off
					        || (l->l_next != (line_p)0 && INSTR(l->l_next) == op_nop)))
						reject(pairs, off, (offset)2 * ws);
					break;
				case op_lol:
				case op_stl:
				case op_inl:
				case op_del:
				case op_zrl:
				case op_lil:
				case op_sil:
					off = off_set(l);
					pair = find_pair(pairs, off, (offset)ws);
					if (pair != (pair_p)0 && off != pair->off && off != pair->off + ws)
						reject(pairs, off, (offset)ws);
					break;
			}
		}
	}
}

static void split_use(line_p l)
{
	/* The word that is pushed or popped first keeps the place of l. */

	bool load = INSTR(l) == op_ldl;
	offset off = off_set(l);
	offset first = load ? off + ws : off;
	line_p second = int_line(load ? off : off + ws);

	l->l_instr = second->l_instr = load ? op_lol : op_stl;
	if ((short)first == first)
	{
		TYPE(l) = OPSHORT;
		SHORT(l) = (short)first;
	}
	else
	{
		TYPE(l) = OPOFFSET;
		OFFSET(l) = first;
	}
	appnd_line(second, l);
}

void split_doubles(proc_p p)
{
	pair_p pairs, pair, next;
	bblock_p b;
	line_p l;
	arg_p arg;

	pairs = collect_pairs(p);
	if (pairs == (pair_p)0)
		return;
	check_uses(p, pairs);
	for (b = p->p_start; b != (bblock_p)0; b = b->b_next)
	{
		for (l = b->b_start; l != (line_p)0; l = l->l_next)
		{
			if ((INSTR(l) == op_ldl || INSTR(l) == op_sdl)
			    && (pair = find_pair(pairs, off_set(l), (offset)2 * ws)) != (pair_p)0
			    && pair->ok)
			{
				split_use(l);
				l = l->l_next;
			}
		}
	}
	for (pair = pairs; pair != (pair_p)0; pair = next)
	{
		next = pair->next;
		if (pair->ok)
		{
			arg = ARG(pair->mes);
			appnd_line(
			    reg_mes(pair->off + ws, ws, (int)aoff(arg, 3), (int)aoff(arg, 4)), pair->mes);
			arg->a_next->a_next->a_a.a_offset = ws;
		}
		oldcore((char*)pair, sizeof(struct pair));
	}
}
