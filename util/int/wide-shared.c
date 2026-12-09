/* Admission and execution policy for the restricted 4/8 tracer. The
 * generated DoCases and the same handlers as the narrow VM execute it. */
#include <stdlib.h>
#include <string.h>

#include "em_abs.h"
#include "em_mnem.h"
#include "global.h"
#include "fra.h"
#include "io.h"
#include "mem.h"
#include "proctab.h"
#include "read.h"
#include "rsb.h"
#include "segment.h"
#include "switch.h"
#include "text.h"
#include "whatever.h"
#include "wide.h"

#define MAX_FRAMES 16
#define MAX_STEPS 10000
#define GUEST_EXIT_SELECTOR 1 /* ACK EM _exit; never invoke the host monitor */
/* Only the ignore bits used by the ACK C startup (head_ac.e). */
#define STARTUP_IGNORE_BITS (BIT(EIOVFL) | BIT(EIUND) | BIT(ECONV) | BIT(EFOVFL) | BIT(EFUNFL))

extern int running;

/* Set only by the restricted tracer; the narrow VM never sees it. */
int wide_shared_active;

/* Only the packed parameters supplied by init_wide_startup. Nested
 * callers don't declare an argument extent, so don't admit their LALs. */
static size startup_parameter_width(long offset)
{
	if (offset == 0)
		return wsize;
	if (offset == wsize || offset == wsize + psize)
		return psize;
	return 0;
}

/* The original GDA, after the reserved LIN and FIL slots. The startup
 * vectors extend HP but must not become eligible for these stores. */
static int startup_global_span(ptr addr, ptr bytes, ptr gda_end)
{
	return addr >= FILN_AD + (ptr)psize && !(addr % wsize)
	    && addr <= gda_end && bytes <= gda_end - addr;
}

/* Only explicit, qualified operand forms; inspect_instr has already
 * refused forms that would use a stack value as the instruction operand. */
static void admit_instruction(struct inspected_instruction ins, ptr gda_end)
{
	long n = ins.operand;
	size bytes;
	int store = 0;

	switch (ins.mnemonic)
	{
		case op_loc:
		case op_cmp:
		case op_bne:
		case op_bra:
		case op_adp:
		case op_sim:
		case op_lim:
			return;
		case op_cal:
			if (!pt_valid(n))
				fatal("EM44W shared: invalid direct procedure identifier");
			return;
		case op_asp:
			if (n < 0 || n % wsize)
				fatal("EM44W shared: ASP requires whole-word caller cleanup");
			return;
		case op_lde:
			/* Only indirect loads may follow the passed startup pointers. */
			if (n < 0 || n % wsize || (ptr)n > gda_end || (ptr)dwsize > gda_end - (ptr)n)
				fatal("EM44W shared: invalid external load span");
			return;
		case op_lae:
			if (PI != ENTRY || n < 0 || !startup_global_span((ptr)n, wsize, gda_end))
				fatal("EM44W shared: invalid startup global address");
			return;
		case op_sti:
			if (n != psize)
				fatal("EM44W shared: unsupported STI width");
			if (PI != ENTRY)
				fatal("EM44W shared: STI requires the startup entry");
			return;
		case op_loi:
			/* C argv loads one pointer, then one character. Keep the
			 * existing word load, but no other object sizes. */
			if (n != 1 && n != wsize && n != psize)
				fatal("EM44W shared: unsupported LOI width");
			return;
		case op_adi:
			if (n != wsize)
				fatal("EM44W shared: unsupported ADI width");
			return;
		case op_ads:
		case op_sbs:
		case op_lfr:
		case op_ret:
			if ((n != wsize && n != psize) || (ins.mnemonic == op_ret && PI == ENTRY && n != wsize))
				fatal("EM44W shared: unsupported arithmetic or result width");
			return;
		case op_lal:
			if (n >= 0)
			{
				if (PI != ENTRY || !startup_parameter_width(n))
					fatal("EM44W shared: invalid startup parameter offset");
				return;
			}
			/* fall through */
		case op_lol:
			bytes = wsize;
			break;
		case op_ldl:
			bytes = dwsize;
			break;
		case op_stl:
			bytes = wsize;
			store = 1;
			break;
		case op_sdl:
			bytes = dwsize;
			store = 1;
			break;
		default:
			fatal("EM44W shared: unsupported opcode (EM mnemonic %d)", ins.mnemonic);
			return;
	}
	/* Only declared locals are writable, independent of shadow logging.
	 * Parameter reads additionally need runtime backing. */
	if (n % wsize || (n >= 0 && store)
	    || (n < 0 && (n < -proctab[PI].pr_nloc || n > -bytes)))
		fatal("EM44W shared: invalid local or parameter span");
}

static int final_padding(const struct proc* pr, ptr at)
{
	if (pr->pr_ff != DB || DB - at >= (ptr)wsize)
		return 0;
	while (at < DB && !text_loc(at))
		++at;
	return at == DB;
}

/* PC is the end of the checked instruction. Do not admit branches to
 * operands, padding or another procedure, even on an untaken edge. */
static void check_branch(long offset, const unsigned char* starts)
{
	int64_t dest = (int64_t)PC + offset;
	if (dest < (int64_t)tf_ep || dest >= (int64_t)tf_ff || !starts[dest])
		fatal("EM44W shared: branch target is not an instruction in this procedure");
}

static void admit_exit_edges(const unsigned char* starts, long exit_proc, ptr entry_tail)
{
	/* Text is immutable and these are the only admitted transfers: RET
	 * from ordinary procedures, in-fragment branches, and direct CAL. */
	for (PI = 0; PI < NProc; ++PI)
	{
		const struct proc* pr = &proctab[PI];
		for (ptr at = pr->pr_ep; at < pr->pr_ff && starts[at]; at = PC)
		{
			newPC(at);
			struct inspected_instruction ins = inspect_instr();
			if (ins.mnemonic == op_bra || ins.mnemonic == op_bne)
				check_branch(ins.operand, starts);
			if (ins.mnemonic == op_ret && PI == ENTRY)
				fatal("EM44W shared: return in nonreturning entry");
			if (ins.mnemonic == op_cal && ins.operand == ENTRY)
				fatal("EM44W shared: nonreturning entry cannot be called");
			if (ins.mnemonic == op_cal && ins.operand == exit_proc && at != entry_tail)
				fatal("EM44W shared: guest exit must be called at the end of entry");
		}
	}
}

static unsigned char* admit_text(ptr gda_end, long* exit_proc)
{
	unsigned char* starts = calloc((size_t)DB, 1);
	if (!starts)
		fatal("EM44W shared: cannot allocate instruction boundaries");
	ptr entry_tail = DB;
	long entry_target = -1;
	*exit_proc = -1;

	for (PI = 0; PI < NProc; ++PI)
	{
		const struct proc* pr = &proctab[PI];
		struct inspected_instruction last = {0, 0};
		ptr last_at = pr->pr_ep;
		unsigned count = 0;
		int exit_prefix = 1;

		for (ptr at = pr->pr_ep; at < pr->pr_ff; at = PC)
		{
			if ((last.mnemonic == op_ret || last.mnemonic == op_mon
			        || (PI == ENTRY && last.mnemonic == op_cal)) && final_padding(pr, at))
				break;
			newPC(at);
			struct inspected_instruction ins = inspect_instr();
			if (ins.mnemonic == op_mon && count == 2 && exit_prefix && PI != ENTRY
			    && pr->pr_nloc == 0 && (PC == pr->pr_ff || final_padding(pr, PC)))
			{
				if (*exit_proc >= 0)
					fatal("EM44W shared: more than one guest exit procedure");
				*exit_proc = PI;
			}
			else
				admit_instruction(ins, gda_end);
			/* Recognize exactly the status-only ACK EM _exit leaf shape.
			 * No branch, arbitrary selector, other effect or continuation. */
			exit_prefix = exit_prefix && ((count == 0 && ins.mnemonic == op_lol && !ins.operand)
			    || (count == 1 && ins.mnemonic == op_loc && ins.operand == GUEST_EXIT_SELECTOR));
			starts[at] = 1;
			last = ins;
			last_at = at;
			++count;
		}
		if (PI == ENTRY && last.mnemonic == op_cal)
		{
			entry_tail = last_at;
			entry_target = last.operand;
		}
		else if (last.mnemonic != op_ret && last.mnemonic != op_mon)
			fatal("EM44W shared: procedure must end at a return boundary");
	}
	if (entry_tail != DB && entry_target != *exit_proc)
		fatal("EM44W shared: procedure must end at a return boundary or call guest exit");
	if (*exit_proc >= 0)
	{
		if (entry_tail == DB)
			fatal("EM44W shared: guest exit must be called at the end of entry");
		admit_exit_edges(starts, *exit_proc, entry_tail);
	}
	return starts;
}

static void check_operands(struct inspected_instruction ins, unsigned depth,
    const unsigned char* starts, ptr gda_end, long exit_proc)
{
	ptr available = LB - proctab[PI].pr_nloc - SP;
	ptr need = 0;
	long n = ins.operand;

	switch (ins.mnemonic)
	{
		case op_bne:
			need = 2 * wsize;
			/* fall through */
		case op_bra:
			check_branch(n, starts);
			break;
		case op_cal:
			if (depth == MAX_FRAMES)
				fatal("EM44W shared: frame budget exhausted");
			if (n == exit_proc && (depth != 1 || available != (ptr)wsize))
				fatal("EM44W shared: guest exit requires exactly one status word in the initial frame");
			break;
		case op_ret:
		case op_asp:
			need = (ptr)n;
			break;
		case op_cmp:
		case op_sbs:
			need = 2 * psize;
			break;
		case op_adi:
			need = 2 * wsize;
			break;
		case op_ads:
			need = psize + n;
			break;
		case op_adp:
		case op_loi:
			need = psize;
			break;
		case op_sim:
		case op_stl:
			need = wsize;
			break;
		case op_sdl:
			need = dwsize;
			break;
		case op_sti:
			if (depth != 1)
				fatal("EM44W shared: STI requires the initial startup frame");
			need = psize + n;
			break;
		case op_lal:
			if (n >= 0)
			{
				if (depth != 1)
					fatal("EM44W shared: parameter LAL requires the initial startup frame");
				if (!is_in_stack(loc_addr(n), startup_parameter_width(n)))
					fatal("EM44W shared: unbacked startup parameter address");
			}
			break;
		case op_lol:
		case op_ldl:
			if (!is_in_stack(loc_addr(n), ins.mnemonic == op_lol ? wsize : dwsize))
				fatal("EM44W shared: unbacked local or parameter read");
			break;
		case op_lfr:
			if (FRA_def != DEFINED || n != FRASize)
				fatal("EM44W shared: no matching function result");
			break;
	}
	if (need > available)
		fatal("EM44W shared: insufficient operand bytes in frame");
	if (ins.mnemonic == op_ret && need != available)
		fatal("EM44W shared: unconsumed operand bytes at return");
	if (ins.mnemonic == op_sim && (st_lduw(SP) & ~(unsigned long)STARTUP_IGNORE_BITS))
		fatal("EM44W shared: unsupported SIM mask");
	if (ins.mnemonic == op_sti && !startup_global_span(st_lddp(SP), (ptr)n, gda_end))
		fatal("EM44W shared: invalid startup global write span");
	if (ins.mnemonic == op_loi)
	{
		ptr addr = st_lddp(SP);
		/* Check the source size, not the word-rounded result size.
		 * All admitted results fit in the pointer slot just consumed. */
		if (!is_in_mem(addr, (ptr)n))
			fatal("EM44W shared: unbacked indirect load");
	}
}

int run_wide_shared(const unsigned char* code, size_t code_size, const unsigned char* globals,
    size_t globals_size, const struct proc* procedures, size_t proc_count, size_t entry,
    int argc, char** argv)
{
	wide_shared_active = 1;
	wsize = 4;
	psize = dwsize = 8;
	wsizem1 = wsize - 1;
	i_minsw = I_MINS4;
	i_maxsw = I_MAXS4;
	i_maxuw = I_MAXU4;
	min_off = I_MINS4;
	max_off = I_MAXS4;
	max_addr = (ptr)(UINT64_C(0x100010000) - 1);
	FRALimit = 2 * psize;
	NTEXT = (size)code_size;
	NPROC = (long)proc_count;
	ENTRY = (long)entry;
	PreIgnMask = IgnMask = 0;
	OnTrap = TR_HALT;
	ES_def = UNDEFINED;

	init_rsb();
	init_text();
	memcpy(text, code, code_size);
	/* The reader caps globals_size at 1 MiB. The aligned startup extent
	 * independently adds at most 4 KiB and is backed before any stores. */
	init_data((ptr)globals_size + (ptr)wide_startup_size(argc, argv));
	memcpy(data, globals, globals_size);
	putLIN(0);
	putFIL(0);
	init_stack();
	for (size_t i = 0; i < proc_count; ++i)
	{
		if ((ptr)procedures[i].pr_nloc > ML + 1 - SL - rsbsize)
			fatal("EM44W shared: procedure locals exceed stack backing");
	}
	/* The wide reader has already checked the records and their extents.
	 * Install them in identity order without deriving the extents again. */
	init_proctab();
	memcpy(proctab, procedures, proc_count * sizeof(*proctab));
	if ((ptr)(wsize + 2 * psize + rsbsize + proctab[ENTRY].pr_nloc) > SP - SL)
		fatal("EM44W shared: stack budget exhausted by startup frame");
	long exit_proc;
	unsigned char* starts = admit_text((ptr)globals_size, &exit_proc);
	init_FRA();
	init_AB_list();

	/* No inherited environment, installed signal handlers, line stops or monitor. */
	PI = -1;
	PC = 0;
	init_wide_startup((ptr)globals_size, argc, argv);
	running = 1;
	call(ENTRY, RSB_STP);
	unsigned depth = 1;
	int result = -1;
	for (unsigned step = 0; running; ++step)
	{
		if (step == MAX_STEPS)
			fatal("EM44W shared: instruction budget exhausted");
		ptr at = PC;
		newPC(at);
		if (!starts[at])
			fatal("EM44W shared: PC is not an admitted instruction boundary");
		struct inspected_instruction ins = inspect_instr();
		if (ins.mnemonic == op_mon)
		{
			/* Handle the only admitted MON without dispatching to DoMON.
			 * No host call and no resuming the saved caller PC. */
			if (PI != exit_proc || depth != 2 || LB - SP != (ptr)(2 * wsize)
			    || st_lduw(SP) != GUEST_EXIT_SELECTOR)
				fatal("EM44W shared: invalid guest exit state");
			result = (int)(st_lduw(SP + wsize) & 255);
			running = 0;
			break;
		}
		check_operands(ins, depth, starts, (ptr)globals_size, exit_proc);
		newPC(at);
		do_instr(nextPCbyte());
		if (ins.mnemonic == op_cal)
			++depth;
		else if (ins.mnemonic == op_ret)
			--depth;
	}
	/* The original bounded --wide runner returned the low byte. Leave
	 * the legacy entry convention in DoRET/ES unchanged. */
	if (result < 0)
		result = btou(FRA[0]);
	free(starts);
	return result;
}
