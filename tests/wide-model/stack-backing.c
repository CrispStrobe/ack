/* Real narrow-interpreter stack/shadow backing witness.
 *
 * Linked against util/int; no mocks.  Checks the byte and shadow images of
 * the operand stack through the real store/load/push/pop entry points and
 * compares them with independent literal bytes, then exercises the range
 * predicates at the last backed byte, one past it, and at a length that
 * wraps a naive "a + n" test into a small valid-looking value.
 *
 * Usage: stack-backing selftest   -- assertions, exit 0 on success
 *        stack-backing refuse     -- a checked access past the backing must
 *                                    trap (fatal diagnostic, exit 1), not
 *                                    dereference memory
 */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern FILE* mess_fp; /* from io.c; the trap path logs here */
extern char* prog_name; /* from io.c */

#ifndef _WIN32
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#include "em_abs.h"
#include "global.h"
#include "mem.h"
#include "shadow.h"
#include "stack.h"
#include "trap.h"

extern int running; /* from main.c: suppress core_dump in this harness */
extern FILE* mess_fp; /* from io.c; the trap path logs here */
extern char* prog_name; /* from io.c */

static int failures;

static void require(int cond, const char* name)
{
	if (!cond)
	{
		printf("FAIL %s\n", name);
		failures++;
	}
}

static void check_stack(size word, size pointer, ptr limit)
{
	ptr top, old_sp, bottom, last, slot;
	const ptr bits = pointer == 2 ? 0x9234UL : 0xfedc9234UL;
	const unsigned char bytes[] = {0x34, 0x92, 0xdc, 0xfe};
	unsigned char shadow_image[8];
	int i;

	wsize = word;
	wsizem1 = word - 1;
	psize = pointer;
	max_addr = limit;
	init_stack();

	/* Empty stack: only the empty span at the exclusive top is legal. */
	require(SP == ML + 1, "init/exclusive top");
	require(is_in_stack(SP, 0), "empty span at top");
	require(!is_in_stack(SP, 1), "top byte has no backing");
	require(!is_in_stack(SP - 1, 0), "empty span below top");

	incSP(64);
	require(SP == ML + 1 - 64, "incSP/guest address");
	top = SP;

	/* The last backed guest byte is host byte 0 of the allocation. */
	last = ML;
	st_stn(last, 0x5a, 1);
	require((unsigned char)stack[0] == 0x5a, "last byte/host index 0");
	require(stack_loc(last) == stack[0], "last byte/mapping");
	require(st_sh(last) == SH_INT, "last byte/shadow");
	require(&st_sh(last) == stack_sh + (ML - last), "last byte/shadow index");

	/* Last full pointer slot, both bytes and shadow, literal oracle. */
	slot = ML - pointer + 1;
	require(is_in_stack(slot, pointer), "last full slot backed");
	require(!is_in_stack(slot, pointer + 1), "last full slot + 1 refused");
	require(!is_in_stack(slot + 1, pointer), "slot one byte too high refused");
	st_stdp(slot, bits);
	for (i = 0; i < pointer; i++)
	{
		require((unsigned char)stack[pointer - 1 - i] == bytes[i], "slot bytes/reversed host");
		require((unsigned char)stack_loc(slot + i) == bytes[i], "slot bytes/guest order");
		require(st_sh(slot + i) == SH_DATAP, "slot shadow");
		require(stack_sh[pointer - 1 - i] == SH_DATAP, "slot shadow/independent index");
		require(st_lddp(slot) == bits, "slot load");
	}
	st_prot(slot, pointer);
	require(is_st_prot(slot) && is_st_prot(slot + pointer - 1), "slot protected");
	st_unprot(slot, pointer);
	require(!is_st_prot(slot) && !is_st_prot(slot + pointer - 1), "slot unprotected");

	/* Grow past the initial allocation: realloc keeps the top byte at
	   index 0, clears the newly exposed shadow bytes and preserves data. */
	old_sp = SP;
	incSP(1200);
	require(SP < old_sp && SL <= SP, "growth past initial allocation");
	bottom = SP;
	require(st_sh(old_sp - 1) == UNDEFINED, "growth clears shadow at old SP-1");
	require(stack_sh[ML - (old_sp - 1)] == UNDEFINED, "growth clears shadow/independent index");
	require((unsigned char)stack[0] == bytes[pointer - 1], "growth preserves last byte");
	require(st_lddp(slot) == bits, "growth preserves slot");

	/* Fill the deepest slot from the host side, then read it back through
	   the checked stack load; the shadow is set explicitly. */
	for (i = 0; i < pointer; i++)
	{
		require(st_sh(bottom + i) == UNDEFINED, "new slot shadow undefined");
		stack[ML - bottom - i] = (char)bytes[i];
		st_dp(bottom + i);
	}
	memset(shadow_image, 0, sizeof shadow_image);
	for (i = 0; i < pointer; i++)
		shadow_image[i] = st_sh(bottom + i);
	for (i = 0; i < pointer; i++)
		require(shadow_image[i] == SH_DATAP, "new slot shadow coded");
	require(st_lddp(bottom) == bits, "deep slot load");
	require(&stack_loc(bottom) == stack + (ML - bottom), "deep slot mapping");
	require(st_lddp(bottom) == st_lddp(slot), "distinct slots agree");

	/* Zero-length and wrapped ranges must not be accepted as backed. */
	require(is_in_stack(bottom, 0), "empty span inside backing");
#if ULONG_MAX > 0xFFFFFFFFUL
	{
		ptr huge = (ptr)(~0UL - 3); /* UINT64_MAX-3 */
		require(!is_in_stack(huge, 8), "span/addition-overflow");
		require(!is_in_stack(huge - 1, 8), "span/addition-overflow/off by one");
		require(!is_in_stack(huge, 0), "empty span above top");
	}
#endif
	{
		ptr huge = (ptr)~0UL;
		require(!is_in_stack(huge, 1), "span/pointer-width-maximum");
	}

	/* Data range predicate uses the same ordered form. */
	HP = 1000;
	require(is_in_data(997, 3), "data span/last three bytes");
	require(!is_in_data(997, 4), "data span/one past");
	require(!is_in_data((ptr)~0UL - 3, 8), "data span/addition-overflow");
	require(is_in_data(1000, 0), "data empty span at HP");

	decSP(1200);
	require(SP == old_sp, "shrink/restores SP");
	require(!is_in_stack(bottom, pointer), "freed slot refused");

	free(stack_sh);
	free(stack);
	stack = NULL;
	stack_sh = NULL;
}

#ifndef _WIN32
/* Run one checked access that must be refused: EMEMFLT trap, no dereference. */
static int refuse_probe(void)
{
	pid_t pid = fork();

	if (pid == 0)
	{
		size word = 4, pointer = 4;
		wsize = word;
		wsizem1 = word - 1;
		psize = pointer;
		max_addr = 2147483643UL;
		init_stack();
		prog_name = "stack-backing";
		running = 0; /* fatal() must not dump a partly initialised machine */
		mess_fp = tmpfile(); /* the warning/trap path writes the message file */
		init_wmsg();
		OnTrap = TR_HALT;
		/* UINT64_MAX + 3 - 1 wraps to 1, so the old predicate accepted this
		   (aligned) span and formed an address far outside the allocation. */
		(void)st_ldu((ptr)~0UL, 3);
		_exit(0); /* unreachable if the check traps */
	}
	if (pid < 0)
	{
		perror("fork");
		return -1;
	}
	{
		int status;

		waitpid(pid, &status, 0);
		if (WIFSIGNALED(status))
		{
			return 128 + WTERMSIG(status);
		}
		return WEXITSTATUS(status);
	}
}
#endif

int main(int argc, char** argv)
{
	if (argc > 1 && strcmp(argv[1], "refuse") == 0)
	{
#ifndef _WIN32
		int status = refuse_probe();
		/* A clean trap is exit 1 with a trap diagnostic; a signal means the
		   pointer was formed and dereferenced. */
		printf("refuse status %d\n", status);
		return status == 1 ? 0 : 1;
#else
		return 77;
#endif
	}
	check_stack(2, 2, 65533UL);
	check_stack(2, 4, 2147483645UL);
	check_stack(4, 4, 2147483643UL);
	if (failures)
	{
		printf("%d failure(s)\n", failures);
		return 1;
	}
	puts("stack bytes, shadow, growth and ranges: 2/2 2/4 4/4 passed");
	return 0;
}