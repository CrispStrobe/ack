/* Exercise the shared opcode handlers on a small, high guest stack.
 * Synthetic pointer bits are compared as bytes, never dereferenced. */
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "em_abs.h"
#include "global.h"
#include "mem.h"
#include "segment.h"
#include "shadow.h"
#include "switch.h"
#include "trap.h"

extern FILE* mess_fp;
extern char* prog_name;

enum operation { ADS, SBS };

static const struct
{
	const char* name;
	enum operation op;
	size width;
	uint64_t left, right;
	unsigned char result[8];
} cases[] = {
	{ "ads8-carry", ADS, 8, 0x1fffffff0, 0x100000020, { 0x10, 0, 0, 0, 3 } },
	{ "ads8-negative", ADS, 8, 0x200000004, UINT64_MAX - 7,
	    { 0xfc, 0xff, 0xff, 0xff, 1 } },
	{ "ads8-wrap", ADS, 8, UINT64_MAX, 1, { 0 } },
	{ "ads4-positive", ADS, 4, 0x1fffffff0, 0x20, { 0x10, 0, 0, 0, 2 } },
	{ "ads4-negative", ADS, 4, 0x200000004, 0xfffffff8, { 0xfc, 0xff, 0xff, 0xff, 1 } },
	{ "sbs8-positive", SBS, 8, 0x200000004, 0x1fffffff8, { 12 } },
	{ "sbs8-negative", SBS, 8, 0x1fffffff8, 0x200000004,
	    { 0xf4, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff } },
	{ "sbs8-max", SBS, 8, 0xfffffffffffffffe, 0x7fffffffffffffff,
	    { 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x7f } },
	{ "sbs8-min", SBS, 8, 0x1, 0x8000000000000001, { [7] = 0x80 } },
	{ "sbs4-max", SBS, 4, 0x280000000, 0x200000001, { 0xff, 0xff, 0xff, 0x7f } },
	{ "sbs4-min", SBS, 4, 0x200000001, 0x280000001, { [3] = 0x80 } },
	{ "sbs8-positive-overflow", SBS, 8, 0x8000000000000001, 0x1, { 0 } },
	{ "sbs8-negative-overflow", SBS, 8, 0x1, 0x8000000000000002, { 0 } },
	{ "sbs4-positive-overflow", SBS, 4, 0x280000001, 0x200000001, { 0 } },
	{ "sbs4-negative-overflow", SBS, 4, 0x200000001, 0x280000002, { 0 } },
};

static int check_slot(size width, ptr expected_sp, const unsigned char* expected, int tag)
{
	if (SP != expected_sp)
	{
		fprintf(stderr, "wrong stack effect\n");
		return 2;
	}
	for (size i = 0; i < width; i++)
	{
		if (btou(stack_loc(SP + i)) != expected[i] || !is_st_set(SP + i, 1, tag))
		{
			fprintf(stderr, "wrong result byte or tag at offset %ld\n", i);
			return 2;
		}
	}
	if (st_lduw(SP + width) != 0x12345678)
	{
		fprintf(stderr, "changed adjacent word\n");
		return 2;
	}
	return 0;
}

int main(int argc, char** argv)
{
	if (argc != 2)
		return 2;
#if ULONG_MAX < UINT64_MAX
	fprintf(stderr, "the shared ptr interface still requires a 64-bit unsigned long for 4/8\n");
	return 77;
#endif
	prog_name = "pointer-arithmetic";
	mess_fp = tmpfile();
	if (!mess_fp)
		return 2;
	init_wmsg();
	OnTrap = TR_ABORT;
	/* Wide subtraction must refuse overflow irrespective of narrow TEST/ignore policy. */
	must_test = 0;
	IgnMask = BIT(EIOVFL);
	wsize = 4;
	wsizem1 = wsize - 1;
	dwsize = 2 * wsize;
	psize = 8;
	min_off = I_MINS4;
	max_off = I_MAXS4;
	max_addr = (ptr)UINT64_C(0x200000003);
	init_stack(); /* 1000 real bytes; no case grows it. */
	init_AB_list();
	wpush(0x12345678);
	ptr base = SP;
	if (!strcmp(argv[1], "adp-mapped"))
	{
		/* Both the source and destination are live words in the same frame. */
		wpush(0x55);
		dppush(base);
		DoADP(-4);
		if (SP != base - 12 || dppop() != base - 4 || st_lduw(base - 4) != 0x55)
			return 2;
		return 0;
	}
	for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++)
	{
		if (strcmp(argv[1], cases[i].name))
			continue;
		dppush((ptr)cases[i].left);
		if (cases[i].op == SBS)
		{
			dppush((ptr)cases[i].right);
			DoSBS(cases[i].width);
			return check_slot(cases[i].width, base - cases[i].width, cases[i].result, SH_INT);
		}
		if (cases[i].width == 8)
			upush64(cases[i].right);
		else
			wpush((long)cases[i].right);
		DoADS(cases[i].width);
		return check_slot(psize, base - psize, cases[i].result, SH_DATAP);
	}
	return 2;
}