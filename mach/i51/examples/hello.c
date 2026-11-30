/* Print over UART1 (9600 baud, 8N1, 11.0592 MHz crystal), then once a
 * second-ish a counter, forever: a console check for the bench.
 *
 *   ack -mstc12 -O -o hello.ihx hello.c
 *
 * LINES > 0 prints that many counter lines and exits (emulator check). */
#include <stdio.h>

#ifndef LINES
#define LINES 0
#endif

static void pause(void)
{
	volatile unsigned int i, j;
	for (i = 0; i < 20; i++)
		for (j = 0; j < 1000; j++)
			;
}

int main(void)
{
	unsigned int n = 0;

	printf("hello from ACK on the 8051\n");
	for (;;)
	{
		printf("tick %u\n", n);
		if (LINES && ++n == LINES)
			return 0;
		if (!LINES)
			n++;
		pause();
	}
}
