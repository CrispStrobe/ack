/* Real narrow-interpreter function-result transfers.
 *
 * Linked against util/int (no mocks).  Checks the two copies that move a
 * function result between the Function Return Area and the operand stack
 * (pushFRA/popFRA) as literal bytes and per-byte shadow tags, at the last
 * backed guest byte, with the legacy max(sz, wsize) stack motion and the
 * legacy "shadow undefined beyond FRASize" rule, for 2/2, 2/4 and 4/4.
 * Then refuses, in a child process, the four transfers that must not move a
 * byte: a pop wider than the Function Return Area, a push wider than it, a
 * pop whose span runs past the backed top of the stack, and a local base
 * whose Return Status Block does not fit in the stack.
 *
 * Usage: fra-transfer selftest         -- assertions, exit 0 on success
 *        fra-transfer <refusal>       -- one refusal per process:
 *                                        frabound, pushbound, fraspan,
 *                                        rsbextent; exit 1 on a clean trap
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
#include "fra.h"
#include "rsb.h"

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

/* One distinguishable byte and one distinguishable shadow tag per position,
 * so a copy that moves the right number of bytes in the wrong order, or takes
 * the tag from the wrong byte, is visible. */
static const unsigned char pattern[16] = {0x10, 0x32, 0x54, 0x76, 0x98, 0xba, 0xdc, 0xfe,
                                          0x01, 0x23, 0x45, 0x67, 0x89, 0xab, 0xcd, 0xef};
#define TAG(i) ((char)((i) % 2 ? SH_FLOAT : SH_INT))
#define SENT_BYTE ((unsigned char)0xa5)
#define SENT_TAG ((char)0x7f) /* every type bit, no protection bit */
#define TOP_FILL ((unsigned char)0x5a)

static void put_guest(ptr a, size n)
{
	size i;

	for (i = 0; i < n; i++)
	{
		stack_loc(a + i) = (char)pattern[i];
		st_sh(a + i) = TAG(i);
	}
}

static void setup(size word, size pointer, ptr limit, size fralimit)
{
	wsize = word;
	wsizem1 = word - 1;
	psize = pointer;
	max_addr = limit;
	maxstack = 0;
	FRALimit = fralimit;
	init_stack();
	init_rsb();
	init_FRA();
	FRA_def = DEFINED;
}

static void teardown(void)
{
	free(FRA);
	free(FRA_sh);
	free(stack);
	free(stack_sh);
	FRA = NULL;
	FRA_sh = NULL;
	stack = NULL;
	stack_sh = NULL;
}

static void sentinel_fra(size n)
{
	size i;

	for (i = 0; i < n; i++)
	{
		FRA[i] = (char)SENT_BYTE;
		FRA_sh[i] = SENT_TAG;
	}
}

/* Sizes the legacy stack motion can perform: a copy shorter than a word is
 * padded to a word, so a longer copy has to be a whole number of words or
 * newSP refuses the unaligned stack pointer before the transfer. */
static int result_sizes(size word, size fralimit, size* out)
{
	size sz;
	int n = 0;

	for (sz = 1; sz <= fralimit; sz++)
		if (sz <= word || sz % word == 0)
			out[n++] = sz;
	return n;
}

/* popFRA: stack bytes -> Function Return Area. */
static void check_pop(size word, size pointer, ptr limit, size fralimit)
{
	size sizes[16], n, at, sz, i;
	ptr top;

	n = result_sizes(word, fralimit, sizes);
	setup(word, pointer, limit, fralimit);
	incSP(64);
	top = SP;

	for (at = 0; at < (size)n; at++)
	{
		sz = sizes[at];
		/* Rewind and re-establish the source bytes and tags: the legacy
		 * transfer frees max(sz, wsize) bytes, which clears their shadow. */
		newSP(top);
		put_guest(top, fralimit);
		sentinel_fra(fralimit);
		popFRA(sz);
		require(SP == top + max(sz, wsize), "pop/stack motion");
		for (i = 0; i < sz; i++)
		{
			require((unsigned char)FRA[i] == pattern[i], "pop/bytes");
			require(FRA_sh[i] == TAG(i), "pop/shadow tags");
			require((unsigned char)stack_loc(top + i) == pattern[i], "pop/source bytes kept");
		}
		for (i = sz; i < fralimit; i++)
		{
			require((unsigned char)FRA[i] == SENT_BYTE, "pop/sentinel after result");
			require(FRA_sh[i] == SENT_TAG, "pop/sentinel shadow after result");
		}
	}

	/* A result that ends exactly at the last backed guest byte is legal. */
	newSP(ML + 1);
	require(SP == ML + 1, "pop/empty stack");
	incSP(fralimit);
	put_guest(SP, fralimit);
	sentinel_fra(fralimit);
	popFRA(fralimit);
	for (i = 0; i < fralimit; i++)
		require((unsigned char)FRA[i] == pattern[i], "pop/last backed byte");
	require(SP == ML + 1, "pop/last backed byte stack motion");

	/* A zero-size transfer touches nothing and does not move SP. */
	sentinel_fra(fralimit);
	popFRA(0);
	require(SP == ML + 1, "pop/zero size keeps SP");
	require((unsigned char)FRA[0] == SENT_BYTE, "pop/zero size touches nothing");

	teardown();
}

/* pushFRA: Function Return Area -> stack bytes. */
static void check_push(size word, size pointer, ptr limit, size fralimit)
{
	size sizes[16], n, at, sz, i, k;
	ptr base, a;

	n = result_sizes(word, fralimit, sizes);
	setup(word, pointer, limit, fralimit);
	incSP(64);
	base = SP;

	for (at = 0; at < (size)n; at++)
	{
		sz = sizes[at];
		for (k = 0; k <= sz; k += (sz > 1 ? sz - 1 : 1))
		{
			newSP(base);
			/* Recognisable bytes and tags over the region the reservation
			 * will cover and well below it. */
			for (a = base - 32; a <= ML; a++)
			{
				stack_loc(a) = (char)TOP_FILL;
				st_sh(a) = SH_DATAP;
			}

			for (i = 0; i < sz; i++)
			{
				FRA[i] = (char)pattern[i];
				FRA_sh[i] = TAG(i);
			}
			FRASize = k;

			pushFRA(sz);
			require(SP == base - max(sz, wsize), "push/stack motion");
			for (i = 0; i < sz; i++)
			{
				require((unsigned char)stack_loc(SP + i) == pattern[i], "push/bytes");
				require(st_sh(SP + i) == (i < k ? TAG(i) : UNDEFINED), "push/shadow from FRASize");
			}
			/* The reserved but unused tail is cleared, its bytes kept. */
			for (i = sz; i < max(sz, wsize); i++)
			{
				require((unsigned char)stack_loc(SP + i) == TOP_FILL, "push/padding bytes kept");
				require(st_sh(SP + i) == UNDEFINED, "push/padding shadow cleared");
			}
			require((unsigned char)stack_loc(SP - 1) == TOP_FILL, "push/byte below untouched");
			require(st_sh(SP - 1) == SH_DATAP, "push/shadow below untouched");
		}
	}

	/* A transfer at the empty stack still reserves a backed span. */
	newSP(base);
	decSP(64);
	require(SP == ML + 1, "push/empty stack");
	FRASize = fralimit;
	pushFRA(fralimit);
	require(SP == ML + 1 - max(fralimit, wsize), "push/top of stack motion");
	for (i = 0; i < fralimit; i++)
		require((unsigned char)stack_loc(SP + i) == pattern[i], "push/top of stack bytes");

	teardown();
}

/* One refusal per process: the trap is non-returnable, so a successful exit
 * is only possible when a check is missing. */
static int refuse(const char* what)
{
	ptr top;

	if (strcmp(what, "rsbextent") == 0)
	{
		/* 2/4: the two-byte RSB code is readable at ML-1, which is
		 * word-aligned when ML is odd, so the old single-byte in_stack()
		 * test accepted a local base whose twenty-two-byte Return Status
		 * Block cannot fit in the stack. */
		setup(2, 4, 2147483645UL, 8);
		prog_name = "fra-transfer";
		running = 0;
		mess_fp = tmpfile();
		init_wmsg();
		OnTrap = TR_HALT;
		incSP(64);
		st_stw(ML - 1, (long)RSBCODE);
		newLB(ML - 1);
		printf("REACHED newLB accepted local base %lu\n", (unsigned long)(ML - 1));
		return 3;
	}

	setup(4, 4, 2147483643UL, 8);
	prog_name = "fra-transfer";
	running = 0;
	mess_fp = tmpfile();
	init_wmsg();
	OnTrap = TR_HALT;

	incSP(64);
	top = SP;
	sentinel_fra(8);

	if (strcmp(what, "frabound") == 0)
	{
		/* A word-aligned over-size pop: the legacy transfer would copy four
		 * bytes past the eight-byte area and free a legal stack span. */
		popFRA(FRALimit + wsize);
		printf("REACHED popFRA(%ld)\n", (long)FRALimit + wsize);
		return 3;
	}
	if (strcmp(what, "pushbound") == 0)
	{
		pushFRA(FRALimit + wsize);
		printf("REACHED pushFRA(%ld)\n", (long)FRALimit + wsize);
		return 3;
	}
	if (strcmp(what, "fraspan") == 0)
	{
		/* Five bytes are backed above SP (ML is a multiple of the word
		 * size here), so an eight-byte result runs past the top while the
		 * legacy stack motion stays aligned and does not trap. */
		free(stack);
		free(stack_sh);
		stack = NULL;
		stack_sh = NULL;
		wsize = 4;
		wsizem1 = 3;
		psize = 4;
		FRALimit = 8;
		max_addr = 2147483644UL;
		init_stack();
		newSP(ML - 4);
		top = SP;
		require(ML == 2147483644UL, "fraspan/probe top");
		put_guest(top, 5);
		popFRA(8);
		printf("REACHED popFRA(8) at SP %lu\n", (unsigned long)top);
		return 3;
	}
	printf("unknown refusal %s\n", what);
	return 2;
}

#ifndef _WIN32
static int run_refusal(const char* what)
{
	pid_t pid = fork();

	if (pid == 0)
	{
		int status = refuse(what);

		fflush(stdout);
		_exit(status);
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
	setvbuf(stdout, NULL, _IONBF, 0); /* the refusal probes must not lose output */
	if (argc > 1 && strcmp(argv[1], "selftest") != 0)
	{
#ifndef _WIN32
		int status = run_refusal(argv[1]);

		printf("refuse status %d\n", status);
		/* A clean refusal is the specific trap, exit 1; anything that
		 * returns means the transfer happened. */
		return status == 1 ? 0 : 1;
#else
		return 77;
#endif
	}
	mess_fp = tmpfile(); /* the warning path writes here */
	init_wmsg();
	OnTrap = TR_HALT;
	running = 0;
	prog_name = "fra-transfer";
	check_pop(2, 2, 65533UL, 8);
	check_pop(2, 4, 2147483645UL, 8);
	check_pop(4, 4, 2147483643UL, 8);
	check_push(2, 2, 65533UL, 8);
	check_push(2, 4, 2147483645UL, 8);
	check_push(4, 4, 2147483643UL, 8);
	/* A wider Function Return Area only widens the copy, not the layout. */
	check_pop(4, 4, 2147483643UL, 16);
	check_push(4, 4, 2147483643UL, 16);
	if (failures)
	{
		printf("%d failure(s)\n", failures);
		return 1;
	}
	puts("function result bytes, shadow, stack motion and bounds: 2/2 2/4 4/4 passed");
	return 0;
}
