/* Run an 8051 Intel HEX image on emu8051-stc (CrispStrobe/emu8051-stc,
 * MIT) through its C API, headless.
 *
 *   emu8051-run [-p part] [-n cycles] image.ihx < uart-in > uart-out
 *
 * part is emu8051-stc's part number (0 = STC12C5A60S2, the default).
 * stdin is injected into UART1 RX; UART1 TX goes to stdout. The run stops
 * when the CPU reaches a jump to itself (SJMP $), or fails after `cycles`
 * machine cycles (exit 2).
 *
 * Build with that repository's sources:
 *   cc -O2 -I. -I<emu8051-stc> emu8051-run.c <emu8051-stc>/{wasm_api,core,
 *      opcodes,disasm,stc12,debug,checkpoint}.c
 * (-I. supplies a stub emscripten/emscripten.h.) */

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>

void emu_init(int stc12_mode);
void emu_set_part(int part_id);
int emu_load_hex(const char* hex_data, int length);
int emu_run(int cycles);
uint16_t emu_get_pc(void);
uint8_t emu_get_code(int addr);
void emu_serial_write(uint8_t byte);
typedef void (*tx_callback)(uint8_t byte, void* user_data);
void emu_set_serial_callback(tx_callback cb);

static void on_tx(uint8_t byte, void* user_data)
{
	(void)user_data;
	putchar(byte);
}

int main(int argc, char* argv[])
{
	int part = 0, c;
	long budget = 2000000000L, spent = 0;
	static char hex[1 << 20];
	size_t n;
	FILE* f;

	while ((c = getopt(argc, argv, "p:n:")) != -1)
	{
		if (c == 'p')
			part = atoi(optarg);
		else if (c == 'n')
			budget = atol(optarg);
		else
			return 64;
	}
	if (optind != argc - 1)
	{
		fprintf(stderr, "usage: emu8051-run [-p part] [-n cycles] image.ihx\n");
		return 64;
	}
	f = fopen(argv[optind], "rb");
	if (!f)
	{
		perror(argv[optind]);
		return 64;
	}
	n = fread(hex, 1, sizeof(hex) - 1, f);
	fclose(f);

	emu_init(1);
	emu_set_part(part);
	if (emu_load_hex(hex, (int)n) != 0)
	{
		fprintf(stderr, "emu8051-run: bad HEX file\n");
		return 64;
	}
	emu_set_serial_callback(on_tx);
	while ((c = getchar()) != EOF)
		emu_serial_write((uint8_t)c);

	while (spent < budget)
	{
		uint16_t pc = emu_get_pc();
		if (emu_get_code(pc) == 0x80 && emu_get_code(pc + 1) == 0xFE)
		{
			fflush(stdout);
			return 0;
		}
		emu_run(64);
		spent += 64;
	}
	fflush(stdout);
	fprintf(stderr, "emu8051-run: cycle budget exhausted at pc %04x\n", emu_get_pc());
	return 2;
}
