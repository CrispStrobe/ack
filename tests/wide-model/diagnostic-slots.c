/* Exercise the real diagnostic views without admitting another loadfile model. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "global.h"
#include "log.h"
#include "dump.h"
#include "mem.h"
#include "fra.h"
#include "rsb.h"
#include "shadow.h"

static const unsigned char literal[] = {0x10, 0x92, 0x54, 0xfe, 0x98, 0xba, 0xdc, 0xfe};
static const int stack_bytes = 64, data_bytes = 32, fra_bytes = 16;

/* Exact-size allocations so a read past any backing area is visible to ASan. */
static void allocate(void)
{
	stack = calloc(1, stack_bytes);
	stack_sh = calloc(1, stack_bytes);
	data = calloc(1, data_bytes);
	data_sh = calloc(1, data_bytes);
	FRA = calloc(1, fra_bytes);
	FRA_sh = calloc(1, fra_bytes);
	if (!stack || !stack_sh || !data || !data_sh || !FRA || !FRA_sh)
		exit(3);
	ML = stack_bytes - 1;
	SL = SP = 0;
	HL = HP = data_bytes;
	HB = 16;
	FRALimit = fra_bytes;
}

static void place(ptr stack_addr, ptr data_addr, ptr fra_addr, int width)
{
	int i;

	for (i = 0; i < width; i++)
	{
		stack_loc(stack_addr + i) = literal[i];
		st_sh(stack_addr + i) = SH_DATAP;
		data[data_addr + i] = literal[i];
		data_sh[data_addr + i] = SH_DATAP;
		dt_sh(data_addr + i) = SH_DATAP;
		FRA[fra_addr + i] = literal[i];
		FRA_sh[fra_addr + i] = SH_DATAP;
	}
}

int main(int argc, char** argv)
{
	char mask[] = "L=d2+1*1";
	int probe;

	if (argc != 3 && argc != 4)
		return 2;
	probe = argc == 4 && strcmp(argv[3], "fra-unbacked") == 0;
	if (argc == 4 && !probe)
		return 2;
	wsize = atol(argv[1]);
	psize = atol(argv[2]);
	wsizem1 = wsize - 1;
	allocate();
	init_rsb();
	FRASize = 4 + psize;
	FRA_def = UNDEFINED;

	LB = ML + 1 - rsbsize;
	AB = ML + 1;
	stack_loc(LB) = (char)(RSB_CAL & 0xff);
	stack_loc(LB + 1) = (char)(RSB_CAL >> 8);
	for (ptr addr = LB; addr <= ML; addr++)
		st_sh(addr) = SH_PROT;
	/* A tagged pointer slot at 4, the saved PC field, and the same bytes in
	 * the data area, the heap and an (undefined) Function Return Area. */
	place(4, 4, 4, psize);
	place(LB + rsb_PC, HB + 4, 4, psize);
	/* A word-aligned tag run cut short at the end of each area: the first
	 * byte carries no integer/pointer tag, so the run is never a slot. */
	for (ptr addr = HP - wsize; addr < HP; addr++)
		dt_sh(addr) = addr == HP - wsize ? SH_FLOAT : SH_DATAP;

	logarg(mask);
	init_log();
	open_log(1);
	if (probe)
	{
		/* A guest word assigned to FRASize (LFR, or an RTT trap frame) is
		 * not guaranteed to fit the area; the dump must stay inside it. */
		FRASize = FRALimit + 8;
		FRA_def = DEFINED;
		std_all(0, 1);
		close_log();
		return 0;
	}
	std_all(0, 0);
	std_all(0, 1);
	gdad_all(0, 5); /* GMAX clips rows, not pointer annotations. */
	hpd_all();
	FRASize--; /* same backing and tags, but no full logical slot */
	std_all(0, 1);
	/* No RSB in this raw view; the last run is cut short like the heap. */
	for (ptr addr = LB; addr <= ML; addr++)
		st_sh(addr) = addr <= ML - wsize ? UNDEFINED
		                             : (addr == ML - wsize + 1 ? SH_FLOAT : SH_DATAP);
	std_all(0, 1);
	close_log();
	return 0;
}
