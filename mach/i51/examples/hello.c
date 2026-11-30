/* Print over UART1 (9600 baud, 8N1, 11.0592 MHz crystal), then a counter
 * line about every 0.1 s, forever: a console check for the bench.
 * Uses write() rather than printf, so it fits the 8 KB STC89 too.
 *
 *   ack -mstc12 -O -o hello.ihx hello.c
 *
 * LINES > 0 prints that many counter lines and exits (emulator check). */
#include <string.h>
#include <unistd.h>

#ifndef LINES
#define LINES 0
#endif

static void say(const char* s)
{
	write(1, s, strlen(s));
}

static void say_uint(unsigned int n)
{
	char buf[6];
	char* p = buf + sizeof(buf);
	*--p = 0;
	do
		*--p = '0' + n % 10;
	while (n /= 10);
	say(p);
}

static void wait_a_bit(void)
{
	volatile unsigned int i, j;
	for (i = 0; i < 20; i++)
		for (j = 0; j < 1000; j++)
			;
}

int main(void)
{
	unsigned int n = 0;

	say("hello from ACK on the 8051\n");
	for (;;)
	{
		say("tick ");
		say_uint(n);
		say("\n");
		n++;
		if (LINES && n == LINES)
			return 0;
		wait_a_bit();
	}
}
