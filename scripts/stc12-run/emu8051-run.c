/* Run an 8051 Intel HEX image on emu8051-stc (CrispStrobe/emu8051-stc,
 * MIT) through its C API, headless.
 *
 *   emu8051-run [-c] [-P prof] [-p part] [-n cycles] [-R rx-cycle] [-w pins.log] image.ihx < uart-in > uart-out
 *
 * part is emu8051-stc's part number (0 = STC12C5A60S2, the default).
 * stdin is injected into UART1 RX; UART1 TX goes to stdout. The run stops
 * when the CPU reaches a jump to itself (SJMP $), or fails after `cycles`
 * machine cycles (exit 2). With -w, every change the firmware makes to a
 * port pin is logged as "<cycles> P<port>.<bit> <latch> <mode>", where
 * cycles counts machine cycles since reset (to 64) and mode is 0 quasi,
 * 1 push-pull, 2 input, 3 open-drain); pins read back as high. With -c,
 * a finished run prints "cycles <n>" (machine cycles, to 64) to stderr.
 * With -P, the run goes one machine cycle at a time and writes the machine
 * cycles spent at each code address ("<pc hex> <cycles>") to prof, for
 * scripts/i51-profile.py.
 * With -R, hold stdin bytes until the given machine-cycle count. This lets
 * firmware initialise the UART before input arrives; startup clears RI.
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
int emu_tick(void);
uint16_t emu_get_pc(void);
uint8_t emu_get_code(int addr);
void emu_serial_write(uint8_t byte);
typedef void (*tx_callback)(uint8_t byte, void* user_data);
void emu_set_serial_callback(tx_callback cb);
typedef void (*pin_cb)(int port, int bit, int mode, _Bool drive_high, void* ud);
typedef int (*read_cb)(int port, int bit, void* ud);
typedef double (*analog_cb)(int port, int bit, void* ud);
typedef void (*advance_cb)(uint32_t lo, uint32_t hi, void* ud);
void emu_set_board_callbacks(pin_cb, read_cb, analog_cb, advance_cb, void*);

static FILE* pinlog;
static uint64_t now_ns;
static long spent;

static void on_pin(int port, int bit, int mode, _Bool high, void* ud)
{
	(void)ud;
	fprintf(pinlog, "%ld P%d.%d %d %d\n", spent, port, bit, high ? 1 : 0, mode);
}

static int on_read(int port, int bit, void* ud)
{
	(void)port; (void)bit; (void)ud;
	return 1;
}

static double on_analog(int port, int bit, void* ud)
{
	(void)port; (void)bit; (void)ud;
	return 0.0;
}

static void on_advance(uint32_t lo, uint32_t hi, void* ud)
{
	(void)ud;
	now_ns = ((uint64_t)hi << 32) | lo;
}

static void on_tx(uint8_t byte, void* user_data)
{
	(void)user_data;
	putchar(byte);
}

int main(int argc, char* argv[])
{
	int part = 0, c, showcycles = 0;
	FILE* prof = NULL;
	static unsigned long hist[65536];
	long budget = 2000000000L;
	long receive_after = -1;
	static uint8_t rx[65536];
	size_t rx_length = 0;
	static char hex[1 << 20];
	size_t n;
	FILE* f;

	while ((c = getopt(argc, argv, "cP:p:n:R:w:")) != -1)
	{
		if (c == 'w')
		{
			pinlog = fopen(optarg, "w");
			if (!pinlog)
			{
				perror(optarg);
				return 64;
			}
		}
		else if (c == 'c')
			showcycles = 1;
		else if (c == 'P')
		{
			prof = fopen(optarg, "w");
			if (!prof)
			{
				perror(optarg);
				return 64;
			}
		}
		else if (c == 'p')
			part = atoi(optarg);
		else if (c == 'n')
			budget = atol(optarg);
		else if (c == 'R')
		{
			receive_after = atol(optarg);
			if (receive_after < 0)
				return 64;
		}
		else
			return 64;
	}
	if (optind != argc - 1)
	{
		fprintf(stderr, "usage: emu8051-run [-c] [-P prof] [-p part] [-n cycles] [-R rx-cycle] [-w pins.log] image.ihx\n");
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
	if (pinlog)
		emu_set_board_callbacks(on_pin, on_read, on_analog, on_advance, NULL);
	while ((c = getchar()) != EOF)
		if (receive_after < 0)
			emu_serial_write((uint8_t)c);
		else
		{
			if (rx_length == sizeof(rx))
			{
				fprintf(stderr, "emu8051-run: delayed UART input exceeds 65536 bytes\n");
				return 64;
			}
			rx[rx_length++] = (uint8_t)c;
		}

	while (spent < budget)
	{
		if (rx_length && spent >= receive_after)
		{
			for (size_t i = 0; i < rx_length; i++)
				emu_serial_write(rx[i]);
			if (showcycles)
				fprintf(stderr, "rx %zu bytes at cycles %ld\n", rx_length, spent);
			rx_length = 0;
		}
		uint16_t pc = emu_get_pc();
		if (emu_get_code(pc) == 0x80 && emu_get_code(pc + 1) == 0xFE)
		{
			fflush(stdout);
			if (pinlog)
				fclose(pinlog);
			if (showcycles)
				fprintf(stderr, "cycles %ld\n", (long)spent);
			if (prof)
			{
				for (long a = 0; a < 65536; a++)
					if (hist[a])
						fprintf(prof, "%04lx %lu\n", a, hist[a]);
				fclose(prof);
			}
			return 0;
		}
		if (prof)
		{
			emu_tick();	/* one machine cycle */
			hist[pc]++;
			spent++;
		}
		else
		{
			emu_run(64);
			spent += 64;
		}
	}
	fflush(stdout);
	fprintf(stderr, "emu8051-run: cycle budget exhausted at pc %04x\n", emu_get_pc());
	return 2;
}
