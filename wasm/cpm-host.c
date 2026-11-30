/* Bounded host adapter for ACK's existing 8080/CP/M emulator.
 * Each invocation owns a fresh WebAssembly instance. The CPU and BDOS/file
 * implementations remain the same sources used by the native oracle.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <emscripten/emscripten.h>
#include "globals.h"
#include "intel_8080_emulator.h"

uint8_t ram[0x10000];
static uint32_t steps;
static uint32_t step_limit;
static int limit_hit;
static int host_stop;

EMSCRIPTEN_KEEPALIVE void cpm_set_step_limit(uint32_t limit)
{
	step_limit = limit;
}

EMSCRIPTEN_KEEPALIVE uint32_t cpm_get_steps(void)
{
	return steps;
}

EMSCRIPTEN_KEEPALIVE int cpm_limit_hit(void)
{
	return limit_hit;
}

EMSCRIPTEN_KEEPALIVE void cpm_request_stop(void)
{
	host_stop = 1;
}

/* A TTY poll in Emscripten does not know how many buffered input bytes the
 * caller supplied. Keep CP/M console-status queries faithful to that input.
 */
EM_JS(int, cpm_host_input_available, (void), {
	return Module['cpmInputAvailable']() ? 1 : 0;
});

uint8_t i8080_read(uint16_t address) { return ram[address]; }
void i8080_write(uint16_t address, uint8_t value) { ram[address] = value; }
uint8_t i8080_inport(uint8_t address) { return 0; }
void i8080_outport(uint8_t address, uint8_t value) { biosbdos_entry(address); }

void showregs(void)
{
	fprintf(stderr, "8080 pc=%04x sp=%04x af=%04x bc=%04x de=%04x hl=%04x\n",
		i8080_read_reg16(PC), i8080_read_reg16(SP), i8080_read_reg16(AF),
		i8080_read_reg16(BC), i8080_read_reg16(DE), i8080_read_reg16(HL));
}

void emulator_init(void)
{
	steps = 0;
	limit_hit = 0;
	host_stop = 0;
}

void emulator_run(void)
{
	for (;;)
	{
		if (host_stop)
			exit(125);
		if (steps == step_limit)
		{
			limit_hit = 1;
			exit(124);
		}
		/* A one-cycle request executes exactly one complete instruction. Count
		 * before dispatch, since a BDOS call may terminate the native process.
		 */
		steps++;
		i8080_exec(1);
	}
}
