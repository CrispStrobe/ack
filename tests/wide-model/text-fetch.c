/* Real narrow-interpreter operand-fetch witness.
 *
 * Linked against util/int; no mocks.  Checks the checked big-endian operand
 * helpers and the frame of the active procedure that bounds them:
 *
 *   selftest     -- operand decode widths 1/2/4, explicit sign extension at
 *                   both boundaries, byte order, and the pure span table at
 *                   the first, the last and one past the last full operand;
 *                   returns 0 and prints a summary on success.
 *   trap <case>  -- one operand fetch that must be refused with the trap the
 *                   next instruction fetch would have taken, then the message
 *                   number in the warning file.  Cases:
 *                     frag     cross the fragment end, text continues
 *                     text     cross the text end (DB)
 *                     escape   the escape byte would start at the fragment end
 *                     wide     a 4-byte operand crossing the text end
 *                     before   a fetch before the fragment start
 *   No case may be reached without the trap.
 *
 * Build: see tests/wide-model/text-fetch.py (includes the real library).
 */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "em_abs.h"
#include "global.h"
#include "text.h"
#include "proctab.h"
#include "read.h"
#include "trap.h"

extern FILE* mess_fp; /* from io.c */
extern char* prog_name; /* from main.c */
extern int running; /* from main.c */
extern char* load_name; /* from init.c */

static int failures;

static void require(int condition, const char* name)
{
	if (!condition)
	{
		printf("FAIL %s\n", name);
		failures++;
	}
}

#define NTEXT_BYTES 24
#define NPROCS 2

/* proc 0 holds [4,12), proc 1 [12,24); 0..3 is an unmapped prefix. */
static const size_t ep0 = 4, ff0 = 12, ep1 = 12, ff1 = NTEXT_BYTES;

static void model(const char* mess_path)
{
	static const struct
	{
		size nloc;
		ptr ep;
	} procs[NPROCS] = {{0, ep0}, {0, ep1}};
	unsigned char initial[NTEXT_BYTES];
	int i;

	memset(initial, 0, sizeof initial);
	NTEXT = NTEXT_BYTES;
	NPROC = NPROCS;
	init_text();
	memcpy(text, initial, sizeof initial);
	init_proctab();
	for (i = 0; i < NPROCS; i++)
		add_proc(procs[i].nloc, procs[i].ep);

	prog_name = "text-fetch";
	load_name = NULL;
	running = 0; /* fatal() must not dump a partly initialised machine */
	OnTrap = TR_HALT;
	init_wmsg();
	mess_fp = fopen(mess_path, "w");
	if (mess_fp == NULL)
	{
		perror(mess_path);
		exit(2);
	}
}

static void put_bytes(ptr at, const unsigned char* bytes, size n)
{
	memcpy(text + p2i(at), bytes, (size_t)n);
}

/* Decode checks: literal bytes, expected value, and the PC advance. */
static void check_operands(void)
{
	PI = 0;
	newPC(ep0);
	require(PC == ep0, "dispatch/newPC sets PC");
	require(tf_ep == ep0 && tf_ff == ff0, "dispatch/extent follows newPC");

	require(tf_span_ok(ep0, 1) && tf_span_ok(ff0 - 1, 1), "span/first and last byte");
	require(!tf_span_ok(ff0, 1), "span/one past fragment end");
	require(tf_span_ok(ff0 - 2, 2) && !tf_span_ok(ff0 - 1, 2), "span/last full 2-byte operand");
	require(tf_span_ok(ff0 - 4, 4) && !tf_span_ok(ff0 - 3, 4), "span/last full 4-byte operand");
	require(tf_span_ok(ep0, ff0 - ep0) && !tf_span_ok(ep0, ff0 - ep0 + 1), "span/whole fragment");
	require(!tf_span_ok(ep0 - 1, 1), "span/before fragment start");
	require(!tf_span_ok(ep0, 0), "span/zero width is not an operand");
#if ULONG_MAX > 0xFFFFFFFFUL
	require(!tf_span_ok((ptr)~0UL - 3, 8), "span/addition-overflow");
	require(!tf_span_ok((ptr)~0UL, 1), "span/pointer-width maximum");
#endif

	PI = 0;
	newPC(ep0);

	/* Width 2, unsigned and signed: big-endian order first. */
	{
		static const unsigned char be[] = {0x01, 0x02};
		put_bytes(ep0, be, 2);
		PC = ep0;
		require(tf_arg_u(2) == 0x0102UL, "decode/2-byte unsigned is big-endian");
		require(PC == ep0 + 2, "decode/2-byte unsigned advances PC");
		PC = ep0;
		require(tf_arg_u(2) != 0x0201UL, "decode/2-byte unsigned is not little-endian");
		PC = ep0;
		require(tf_arg_s(2) == 0x0102L, "decode/2-byte signed positive");
		require(PC == ep0 + 2, "decode/2-byte signed advances PC");
	}

	/* Sign boundaries, 2 and 4 bytes, with independent literal values. */
	{
		static const struct
		{
			size width;
			unsigned char bytes[4];
			long expected;
		} cases[] = {
		    {2, {0x00, 0x00}, 0L},
		    {2, {0x00, 0x01}, 1L},
		    {2, {0x7f, 0xff}, 32767L},
		    {2, {0x80, 0x00}, -32768L},
		    {2, {0x80, 0x01}, -32767L},
		    {2, {0xff, 0xfe}, -2L},
		    {2, {0xff, 0xff}, -1L},
		    {4, {0x00, 0x00, 0x00, 0x00}, 0L},
		    {4, {0x00, 0x01, 0x23, 0x45}, 74565L},
		    {4, {0x7f, 0xff, 0xff, 0xff}, 2147483647L},
		    {4, {0x80, 0x00, 0x00, 0x00}, -2147483647L - 1L},
		    {4, {0xfe, 0xdc, 0xba, 0x98}, -19088744L},
		    {4, {0xff, 0xff, 0xff, 0xff}, -1L},
		};
		size i;

		for (i = 0; i < sizeof cases / sizeof cases[0]; i++)
		{
			put_bytes(ep0, cases[i].bytes, cases[i].width);
			PC = ep0;
			require(tf_arg_s(cases[i].width) == cases[i].expected, "decode/sign extension");
			require(PC == ep0 + cases[i].width, "decode/sign extension advances PC");
		}
	}

	/* Shortie: the opcode supplies the high order value, one byte follows. */
	{
		static const struct
		{
			int high;
			unsigned char byte;
			long expected;
		} cases[] = {
		    {0, 0x00, 0L}, {0, 0x7f, 127L}, {0, 0xff, 255L}, {1, 0x00, 256L},
		    {-1, 0xfe, -2L}, {-1, 0xff, -1L}, {-1, 0x00, -256L}, {-2, 0x00, -512L},
		};
		size i;

		for (i = 0; i < sizeof cases / sizeof cases[0]; i++)
		{
			put_bytes(ep0, &cases[i].byte, 1);
			PC = ep0;
			require(tf_shortie(cases[i].high) == cases[i].expected, "shortie/value");
			require(PC == ep0 + 1, "shortie/advances PC");
		}
	}

	/* The escape byte is an operand too: checked, one byte. */
	{
		static const unsigned char byte = 0x8a;
		put_bytes(ff0 - 1, &byte, 1);
		PC = ff0 - 1;
		require(nextPCbyte_checked() == 0x8aU, "escape/last byte of fragment");
		require(PC == ff0, "escape/advances PC to the fragment end");
	}

	/* The fast path is the byte at PC after newPC; it must not move PC. */
	{
		PC = ep0;
		newPC(PC);
		require(nextPCbyte() == (unsigned int)(unsigned char)text[p2i(ep0)],
		        "dispatch/fast opcode byte unchanged");
		require(PC == ep0 + 1, "dispatch/fast opcode byte advances PC");
	}
}

static void trap_fetch(const char* name)
{
	if (strcmp(name, "frag") == 0)
	{
		PI = 0;
		newPC(ep0);
		PC = ff0 - 1;
		(void)tf_arg_s(2);
	}
	else if (strcmp(name, "text") == 0)
	{
		PI = 1;
		newPC(ep1);
		PC = ff1 - 1;
		(void)tf_arg_s(2);
	}
	else if (strcmp(name, "escape") == 0)
	{
		PI = 0;
		newPC(ep0);
		PC = ff0;
		(void)nextPCbyte_checked();
	}
	else if (strcmp(name, "wide") == 0)
	{
		PI = 1;
		newPC(ep1);
		PC = ff1 - 3;
		(void)tf_arg_s(4);
	}
	else if (strcmp(name, "before") == 0)
	{
		PI = 0;
		newPC(ep0);
		PC = ep0 - 1;
		(void)tf_arg_s(2);
	}
	else
	{
		fprintf(stderr, "unknown case %s\n", name);
		exit(2);
	}
	printf("REACHED %s\n", name); /* only if the fetch did not trap */
}

int main(int argc, char** argv)
{
	model(argc > 3 ? argv[3] : "text-fetch.mess");
	if (argc > 1 && strcmp(argv[1], "trap") == 0)
	{
		if (argc < 3)
		{
			fprintf(stderr, "usage: text-fetch trap <case> [warning-file]\n");
			return 2;
		}
		trap_fetch(argv[2]);
		return 0;
	}
	if (argc > 1 && strcmp(argv[1], "selftest") != 0)
	{
		fprintf(stderr, "usage: text-fetch selftest\n");
		return 2;
	}
	check_operands();
	if (failures)
	{
		printf("%d failure(s)\n", failures);
		return 1;
	}
	puts("operand decode, sign extension and span controls passed");
	return 0;
}
