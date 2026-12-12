/* Independent LE byte oracles, plus the legacy VM's stack and data callers. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "em_abs.h"
#include "global.h"
#include "mem.h"
#include "ptrslot.h"
#include "shadow.h"
#include "trap.h"

extern FILE* mess_fp;
extern char* prog_name;
extern int running;

static int failures;

static void require(int condition, const char* name)
{
	if (!condition)
	{
		fprintf(stderr, "FAIL %s\n", name);
		failures++;
	}
}

static void check_codec(void)
{
	static const struct
	{
		size_t width;
		uint64_t bits;
		unsigned char le[8], reversed[8];
	} cases[] = {
		{2, UINT64_C(0x9234), {0x34, 0x92}, {0x92, 0x34}},
		{4, UINT64_C(0xfedc9234), {0x34, 0x92, 0xdc, 0xfe}, {0xfe, 0xdc, 0x92, 0x34}},
		{8, UINT64_C(0xfedcba9876543210),
			{0x10, 0x32, 0x54, 0x76, 0x98, 0xba, 0xdc, 0xfe},
			{0xfe, 0xdc, 0xba, 0x98, 0x76, 0x54, 0x32, 0x10}},
	};
	unsigned char slot[16], expected[16];
	uint64_t loaded;

	for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++)
	{
		size_t width = cases[i].width;
		/* The 8-byte cell starts at guest/host offset 4, not 8. */
		for (int stride = -1; stride <= 1; stride += 2)
		{
			size_t offset = stride == 1 ? 4 : 4 + width - 1;
			const unsigned char* bytes = stride == 1 ? cases[i].le : cases[i].reversed;
			memset(expected, 0xa5, sizeof expected);
			memcpy(expected + 4, bytes, width);

			loaded = 0;
			require(ptrslot_load(expected, 4 + width, offset, width, stride, &loaded)
			        && loaded == cases[i].bits, "codec/load literal bytes");
			memset(slot, 0xa5, sizeof slot);
			require(ptrslot_store(slot, 4 + width, offset, width, stride, cases[i].bits)
			        && !memcmp(slot, expected, sizeof slot), "codec/store literal bytes and sentinels");
		}
	}

	/* Valid final byte spans and rejection without modifying either output. */
	require(ptrslot_load(cases[2].reversed, 8, 7, 8, -1, &loaded),
	        "codec/reverse reaches index zero");
	memset(slot, 0xa5, sizeof slot);
	memset(expected, 0xa5, sizeof expected);
	static const struct { size_t extent, offset, width; int stride; } bad[] = {
		{12, 4, 0, 1}, {12, 4, 3, 1}, {16, 4, 9, 1},
		{11, 4, 8, 1}, {12, 6, 8, -1}, {8, 8, 8, -1},
		{0, 0, 2, 1}, {16, SIZE_MAX - 3, 8, 1},
		{16, 4, 8, 0}, {16, 4, 8, 2}, {16, 11, 8, -2},
	};
	for (size_t i = 0; i < sizeof bad / sizeof bad[0]; i++)
	{
		loaded = 0x1133;
		require(!ptrslot_load(slot, bad[i].extent, bad[i].offset, bad[i].width,
		                      bad[i].stride, &loaded) && loaded == 0x1133, "codec/refused load");
		require(!ptrslot_store(slot, bad[i].extent, bad[i].offset, bad[i].width,
		                       bad[i].stride, 0) && !memcmp(slot, expected, sizeof slot),
		        "codec/refused store");
	}
}

static void init_model(size word, size pointer)
{
	wsize = word;
	wsizem1 = word - 1;
	psize = pointer;
	max_addr = pointer == 2 ? 65533UL : word == 2 ? 2147483645UL : 2147483643UL;
	init_stack();
	incSP(32);
	init_data(32);
}

static void check_callers(size word, size pointer)
{
	static const unsigned char from_host[] = {0xcd, 0xab, 0x98, 0xfe};
	static const unsigned char from_store[] = {0x34, 0x92, 0xdc, 0xfe};
	ptr loaded_bits = pointer == 2 ? 0xabcdUL : 0xfe98abcdUL;
	/* For 2/4 these slots are word-aligned but not pointer-aligned. */
	ptr s, d = word;

	init_model(word, pointer);
	s = SP + word;
	memset(stack, 0xa5, 32);
	memset(data, 0xa5, 32);
	for (size i = 0; i < pointer; i++)
	{
		((unsigned char*)stack)[ML - s - i] = from_host[i];
		((unsigned char*)data)[d + i] = from_host[i];
		st_dp(s + i);
		dt_dp(d + i);
	}
	require(st_lddp(s) == loaded_bits, "stack/data pointer load from literal bytes");
	require(dt_lddp(d) == loaded_bits, "data/data pointer load from literal bytes");
	require(st_lddp(s) == dt_lddp(d), "stack and data stride agree");

	for (size i = 0; i < pointer; i++)
	{
		st_ip(s + i);
		dt_ip(d + i);
	}
	require(st_ldip(s) == loaded_bits, "stack/code pointer load from literal bytes");
	require(dt_ldip(d) == loaded_bits, "data/code pointer load from literal bytes");

	/* Warn on an interior (second) byte, then overwrite it and replace its
	 * tag. Supply an oversized value for 2-byte slots to check narrowing. */
	st_sh(s + 1) |= SH_PROT;
	dt_sh(d + 1) |= SH_PROT;
	st_stdp(s, 0xfedc9234UL);
	dt_stdp(d, 0xfedc9234UL);
	for (size i = 0; i < pointer; i++)
	{
		require((unsigned char)stack[ML - s - i] == from_store[i], "stack/data store bytes");
		require((unsigned char)data[d + i] == from_store[i], "data/data store bytes");
		require(st_sh(s + i) == SH_DATAP && dt_sh(d + i) == SH_DATAP, "data pointer tags");
	}
	st_stip(s, 0xfe98abcdUL);
	dt_stip(d, 0xfe98abcdUL);
	for (size i = 0; i < pointer; i++)
	{
		require((unsigned char)stack[ML - s - i] == from_host[i], "stack/code store bytes");
		require((unsigned char)data[d + i] == from_host[i], "data/code store bytes");
		require(st_sh(s + i) == SH_INSP && dt_sh(d + i) == SH_INSP, "code pointer tags");
	}
	require((unsigned char)stack[ML - s + 1] == 0xa5 &&
	        (unsigned char)stack[ML - s - pointer] == 0xa5, "stack store neighbors");
	require((unsigned char)data[d - 1] == 0xa5 &&
	        (unsigned char)data[d + pointer] == 0xa5, "data store neighbors");

	free(stack_sh);
	free(stack);
	free(data_sh);
	free(data);
}

int main(int argc, char** argv)
{
	if (argc == 2 && strcmp(argv[1], "codec") == 0)
	{
		check_codec();
		return failures != 0;
	}
	prog_name = "pointer-slots";
	mess_fp = stderr;
	running = 0;
	init_wmsg();
	OnTrap = TR_HALT;
	if (argc == 2)
	{
		init_model(2, 4);
		/* Word-aligned but only two backed bytes, not four. */
		if (!strcmp(argv[1], "stack-load-short"))
			(void)st_lddp(ML - 1);
		else if (!strcmp(argv[1], "stack-store-short"))
			st_stdp(ML - 1, 0);
		else if (!strcmp(argv[1], "data-load-short"))
			(void)dt_lddp(HP - 2);
		else if (!strcmp(argv[1], "data-store-short"))
			dt_stdp(HP - 2, 0);
		else
			return 2;
		return 0; /* must trap before codec, shadow or memory access */
	}
	check_codec();
	check_callers(2, 2);
	check_callers(2, 4);
	check_callers(4, 4);
	return failures != 0;
}
