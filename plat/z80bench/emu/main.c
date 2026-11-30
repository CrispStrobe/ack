/* Host runner for z80bench images.
 *
 * Emulates the bench memory map (32 KB ROM at 0x0000, 32 KB RAM at 0x8000)
 * and its one I/O port, port 0, on the 8080 core shared with plat/cpm/emu.
 * The i80 backend emits only 8080 instructions, which the Z80 also executes.
 *
 *   emu [-t] [-i byte] [-n budget] image.bin
 *
 * By default each byte written to port 0 is copied to stdout, which is what
 * the plat test suite reads. With -t, each write is printed as "OUT 00 xx".
 * Reads of port 0 return the -i byte (default 0). The run ends when the CPU
 * executes HALT (exit 0), or after budget instructions (exit 2).
 * Writes to ROM are ignored, as on the hardware. */

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "intel_8080_emulator.h"

#define ROM_SIZE 0x8000

static uint8_t memory[0x10000];
static int trace;
static uint8_t input_byte;
static unsigned long rom_writes;

uint8_t i8080_read(uint16_t addr)
{
	return memory[addr];
}

void i8080_write(uint16_t addr, uint8_t value)
{
	if (addr < ROM_SIZE)
	{
		rom_writes++;
		return;
	}
	memory[addr] = value;
}

uint8_t i8080_inport(uint8_t port)
{
	return (port == 0) ? input_byte : 0xff;
}

void i8080_outport(uint8_t port, uint8_t value)
{
	if (trace)
		printf("OUT %02x %02x\n", port, value);
	else if (port == 0)
		putchar(value);
}

static void usage(void)
{
	fprintf(stderr, "usage: emu [-t] [-i byte] [-n budget] image.bin\n");
	exit(64);
}

int main(int argc, char* argv[])
{
	unsigned long budget = 100000000UL;
	unsigned long steps;
	FILE* f;
	size_t n;
	int c;

	while ((c = getopt(argc, argv, "ti:n:")) != -1)
	{
		switch (c)
		{
			case 't': trace = 1; break;
			case 'i': input_byte = (uint8_t)strtoul(optarg, NULL, 0); break;
			case 'n': budget = strtoul(optarg, NULL, 0); break;
			default: usage();
		}
	}
	if (optind != argc - 1)
		usage();

	f = fopen(argv[optind], "rb");
	if (!f)
	{
		perror(argv[optind]);
		return 64;
	}
	n = fread(memory, 1, ROM_SIZE + 1, f);
	fclose(f);
	if (n > ROM_SIZE)
	{
		fprintf(stderr, "emu: image is larger than the 32 KB ROM\n");
		return 64;
	}

	i8080_write_reg16(PC, 0);
	for (steps = 0; steps < budget; steps++)
	{
		if (memory[i8080_read_reg16(PC)] == 0x76) /* HLT */
		{
			fflush(stdout);
			if (rom_writes)
				fprintf(stderr, "emu: %lu writes to ROM ignored\n", rom_writes);
			return 0;
		}
		i8080_exec(1);
	}
	fflush(stdout);
	fprintf(stderr, "emu: instruction budget of %lu exhausted\n", budget);
	return 2;
}
