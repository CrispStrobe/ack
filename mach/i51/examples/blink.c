/* Blink an LED on P1.0 (STC12C5A60S2 / STC15F2K60S2, 11.0592 MHz).
 *
 *   ack -mstc12 -O -o blink.ihx blink.c
 *
 * BLINKS=0 (the default) blinks forever; a positive BLINKS toggles that
 * many times and exits, for the emulator check (scripts/i51-blink.py).
 * DELAY sets the loop count between toggles. */
#if defined(__stc15)
#include <stc15.h>
#else
#include <stc12.h>
#endif

#ifndef BLINKS
#define BLINKS 0
#endif
#ifndef DELAY
#define DELAY 16000	/* about 0.5 s per toggle on the STC12 at 11.0592 MHz */
#endif

static void delay(unsigned int n)
{
	volatile unsigned int i = n;
	while (i)
		i--;
}

int main(void)
{
	unsigned int count = 0;

	for (;;)
	{
		P1 ^= 0x01;
		delay(DELAY);
		if (BLINKS && ++count == BLINKS)
			return 0;
	}
}
