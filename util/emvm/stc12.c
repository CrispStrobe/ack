/* emvm on the STC12C5A60S2 (and other 8051s), built with SDCC:
 *
 *   sdcc -mmcs51 --model-large -DEM_MEMSIZE=... -DEMCODE=__code \
 *        -DEMXDATA=__xdata -I<dir of image.h and optab.h> stc12.c emvm.c
 *
 * The program image is image.h (bin2c.py), placed in code memory. The
 * console is UART0 at 9600 baud from an 11.0592 MHz crystal (timer 1,
 * mode 2), the same as the STC bootloader's default wiring. When the
 * program ends, one status byte follows its output on the UART:
 * the exit status, 0xED if the image's data does not fit EM_MEMSIZE or
 * the stack later runs into the heap (out of memory either way, as the
 * i51 platforms report it), or 0xEE after a trap or other VM failure.
 * Then the CPU enters
 * emvm_halt(), an idle loop: simulators stop at a breakpoint on it. */

#include <8051.h>
#include "emvm.h"
#include "image.h"

uint8_t em_image(uint16_t i)
{
	return (i < sizeof(em_program)) ? em_program[i] : 0;
}

void em_putc(uint8_t c)
{
	while (!TI)
		;
	TI = 0;
	SBUF = c;
}

int em_getc(void)
{
	while (!RI)
		;
	RI = 0;
	return SBUF;
}

void emvm_halt(void)
{
	for (;;)
		;
}

void main(void)
{
	int status;

	SCON = 0x50; /* mode 1, receiver on */
	TMOD = 0x20; /* timer 1, mode 2 */
	TH1 = 0xFD;  /* 9600 baud at 11.0592 MHz */
	TR1 = 1;
	TI = 1;

	status = emvm_run();
	if (status >= 0 && status < 256)
		em_putc((uint8_t)status);
	else
		em_putc(status == EMVM_ENOMEM || status == EMVM_ESTACK ? 0xED : 0xEE);
	while (!TI)
		;
	emvm_halt();
}
