/* Real procedure-index and saved-frame checks on the shared call path.
 *
 * Linked against util/int (no mocks): the real proctab.c, text.c, rsb.c,
 * do_proc.c and stack.c.  The harness builds a minimal machine (text of
 * NOPs, an empty data area, the operand stack) and drives CAL/RET's shared
 * primitives directly:
 *
 *   selftest            -- for 2/2, 2/4 and 4/4, a real call() lays down an
 *                          RSB whose saved PI/PC/LB and code word are the
 *                          caller's, poprsb() restores exactly the caller's
 *                          registers, SP returns to the caller's argument
 *                          base, and a garbled code word is still returned
 *                          as the legacy value instead of trapping;
 *   <probe>             -- one refusal per process.  Each must end in the
 *                          specific trap with no "REACHED" marker:
 *                          pi-negative, pi-high, newpc-pi, entry-past-text,
 *                          nloc-unaligned, nloc-negative, rsb-span, rsb-pi,
 *                          rsb-pi-negative, rsb-pc, rsb-lb.
 *
 * The trap is non-returnable, so a probe that prints or exits 0 is the
 * evidence a check is missing.  Exit 1 on a clean trap, 3 if the refusal
 * did not happen.
 *
 * Usage: call-frame selftest
 *        call-frame <probe>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern FILE* mess_fp; /* from io.c; the trap path logs here */
extern char* prog_name; /* from io.c */

#include "em_abs.h"
#include "global.h"
#include "mem.h"
#include "shadow.h"
#include "stack.h"
#include "trap.h"
#include "fra.h"
#include "rsb.h"
#include "proctab.h"
#include "read.h"
#include "text.h"
#include "linfil.h"
#include "segment.h"
#include "whatever.h"

extern int running; /* from main.c: suppress core_dump in this harness */
extern size maxstack; /* from main.c */

static int failures;

static void require(int cond, const char* name)
{
	if (!cond)
	{
		printf("FAIL %s\n", name);
		failures++;
	}
}

/* Three procedures at text offsets 0, 16 and 34 with 4, 8 and 0 locals:
 * the Phase B witness's own table shape, in every narrow layout. */
static const size nloc[3] = {4, 8, 0};
static const ptr entry[3] = {0, 16, 34};

static void setup(size word, size pointer)
{
	size i;

	wsize = word;
	wsizem1 = word - 1;
	dwsize = 2 * word;
	psize = pointer;
	i_minsw = word == 2 ? I_MINS2 : I_MINS4;
	i_maxsw = word == 2 ? I_MAXS2 : I_MAXS4;
	i_maxuw = word == 2 ? I_MAXU2 : I_MAXU4;
	min_off = pointer == 2 ? (-MAX_OFF2 - 1) : (-MAX_OFF4 - 1);
	max_off = pointer == 2 ? MAX_OFF2 : MAX_OFF4;
	max_addr = pointer == 2 ? 65533UL : 2147483643UL;
	maxstack = 0;
	FRALimit = FRALIMIT;

	NTEXT = 60;
	NPROC = 3;
	NDATA = 0;
	SZDATA = 0;
	init_text();
	for (i = 0; i < (size)NTEXT; i++)
		text[i] = 0; /* NOP */
	init_data(i2p(16));
	init_stack();
	init_AB_list();
	init_rsb();
	init_FRA();
	init_proctab();
	for (i = 0; i < 3; i++)
		add_proc(nloc[i], entry[i]);

	FRA_def = UNDEFINED;
	PI = 0;
	newPC(0);
}

static void teardown(void)
{
	free(text);
	free(data);
	free(data_sh);
	free(stack);
	free(stack_sh);
	free(FRA);
	free(FRA_sh);
	text = NULL;
	data = NULL;
	data_sh = NULL;
	stack = NULL;
	stack_sh = NULL;
	FRA = NULL;
	FRA_sh = NULL;
}

static void prepare(const char* what)
{
	(void)what;
	prog_name = "call-frame";
	running = 0;
	mess_fp = tmpfile();
	init_wmsg();
	OnTrap = TR_HALT;
}

/* A real call, then inspect and unwind the RSB it wrote. */
static void check_call(size word, size pointer)
{
	ptr caller_SP, saved_LB, saved_PC;
	long saved_PI;

	setup(word, pointer);
	prepare("selftest");
	call(0, RSB_STP); /* the entry frame, as the interpreter starts */
	PI = 0;
	newPC(0);
	saved_LB = LB;
	saved_PC = PC;
	saved_PI = PI;
	caller_SP = SP;

	call(1, RSB_CAL); /* entry -> procedure 1 */
	require(PI == 1, "call/PI");
	require(LB == caller_SP - rsbsize, "call/LB is the RSB base");
	require(AB == caller_SP, "call/AB is the argument base");
	require(SP == caller_SP - rsbsize - nloc[1], "call/locals reserved");
	require(PC == entry[1], "call/PC is the entry");

	/* The saved frame metadata, read through the checked accessors. */
	require((long)st_ldu(LB + rsb_rsbcode, wsize) == RSB_CAL, "rsb/code");
	require((long)st_lds(LB + rsb_PI, psize) == saved_PI, "rsb/saved PI");
	require((ptr)st_ldip(LB + rsb_PC) == saved_PC, "rsb/saved PC");
	require((ptr)st_lddp(LB + rsb_LB) == saved_LB, "rsb/saved LB");
	require((long)st_ldu(LB + rsb_LIN, LINSIZE) == getLIN(), "rsb/saved LIN");

	require(poprsb(0) == RSB_CAL, "return/code");
	require(PI == saved_PI, "return/PI");
	require(PC == saved_PC, "return/PC");
	require(LB == saved_LB, "return/LB");
	require(SP == caller_SP, "return/SP is the argument base");

	/* A garbled code word is the legacy "no RSB" result: poprsb returns it
	 * and does not restore anything, which DoRET/DoRTT turn into WRETBAD. */
	pushrsb(RSB_CAL);
	st_stw(LB + rsb_rsbcode, 0);
	require(poprsb(0) == 0, "return/garbled code is returned");

	teardown();
}

/* One refusal per process. */
static int refuse(const char* what)
{
	long bad;

	setup(2, 2);
	prepare(what);

	if (strcmp(what, "pi-negative") == 0)
	{
		PI = 0;
		newPC(0);
		call(-1, RSB_CAL);
		printf("REACHED call(-1) returned\n");
		return 3;
	}
	if (strcmp(what, "pi-high") == 0)
	{
		PI = 0;
		newPC(0);
		call((long)NProc, RSB_CAL);
		printf("REACHED call(NProc) returned\n");
		return 3;
	}
	if (strcmp(what, "newpc-pi") == 0)
	{
		/* No procedure is running and the PC has to be placed anyway: the
		 * fragment lookup needs a PI that names a table entry. */
		PI = -1;
		newPC(0);
		printf("REACHED newPC(PI = -1) returned\n");
		return 3;
	}
	if (strcmp(what, "entry-past-text") == 0)
	{
		/* A table whose only entry is the first byte after the text.
		 * add_proc accepts ep == DB; the call must refuse it. */
		call(0, RSB_STP);
		free(proctab);
		NPROC = 1;
		init_proctab();
		add_proc(0, DB);
		PI = 0;
		call(0, RSB_CAL);
		printf("REACHED call(entry == DB) returned\n");
		return 3;
	}
	if (strcmp(what, "nloc-unaligned") == 0)
	{
		/* A procedure's local area is a whole number of words: a table
		 * entry that says otherwise cannot describe a frame. */
		add_proc(3, 48);
		printf("REACHED add_proc(unaligned locals) returned\n");
		return 3;
	}
	if (strcmp(what, "nloc-negative") == 0)
	{
		add_proc((size)-4, 48);
		printf("REACHED add_proc(negative locals) returned\n");
		return 3;
	}
	if (strcmp(what, "rsb-span") == 0)
	{
		/* A frame base whose Return Status Block does not fit in the
		 * stack: the fields must not be read before it is refused. */
		call(0, RSB_STP);
		LB = ML - 1;
		poprsb(0);
		printf("REACHED poprsb read an unbacked RSB\n");
		return 3;
	}
	if (strcmp(what, "rsb-pi") == 0)
	{
		PI = 0;
		newPC(0);
		pushrsb(RSB_CAL);
		bad = (long)NProc + 5;
		st_stn(LB + rsb_PI, bad, psize);
		poprsb(0);
		printf("REACHED poprsb accepted saved PI %ld\n", bad);
		return 3;
	}
	if (strcmp(what, "rsb-pi-negative") == 0)
	{
		PI = 0;
		newPC(0);
		pushrsb(RSB_CAL);
		st_stn(LB + rsb_PI, -3, psize);
		poprsb(0);
		printf("REACHED poprsb accepted saved PI -3\n");
		return 3;
	}
	if (strcmp(what, "rsb-pc") == 0)
	{
		PI = 0;
		newPC(0);
		pushrsb(RSB_CAL);
		st_stip(LB + rsb_PC, DB);
		poprsb(0);
		printf("REACHED poprsb accepted saved PC %lu\n", (unsigned long)DB);
		return 3;
	}
	if (strcmp(what, "rsb-lb") == 0)
	{
		PI = 0;
		newPC(0);
		pushrsb(RSB_CAL);
		st_stdp(LB + rsb_LB, ML); /* a base with no RSB at all */
		poprsb(0);
		printf("REACHED poprsb accepted saved LB %lu\n", (unsigned long)ML);
		return 3;
	}
	printf("unknown probe %s\n", what);
	return 2;
}

int main(int argc, char** argv)
{
	setvbuf(stdout, NULL, _IONBF, 0);
	if (argc != 2)
		return 2;
	if (strcmp(argv[1], "selftest") == 0)
	{
		check_call(2, 2);
		check_call(2, 4);
		check_call(4, 4);
		if (failures)
		{
			printf("%d failure(s)\n", failures);
			return 1;
		}
		printf("passed\n");
		return 0;
	}
	return refuse(argv[1]);
}
