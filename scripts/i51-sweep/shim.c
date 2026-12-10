/* Console, exit and test library for SDCC -mmcs51 builds of the plat tests
 * (scripts/i51-sweep.py): UART1 at 9600 baud from 11.0592 MHz, and the
 * status byte after the output, as the i51 platforms do. ENTRY is the
 * test's entry point: _m_a_i_n, or the test's main renamed. */
#include <8051.h>
#include "test.h"

extern int ENTRY(void);

int putchar(int c)
{
	while (!TI)
		;
	TI = 0;
	SBUF = (unsigned char)c;
	return c;
}

int write(int fd, const void* buf, unsigned int n)
{
	const char* p = buf;
	unsigned int i;
	(void)fd;
	for (i = 0; i < n; i++)
		putchar(p[i]);
	return n;
}

int read(int fd, void* buf, unsigned int n)
{
	char* p = buf;
	unsigned int i;
	(void)fd;
	for (i = 0; i < n; i++)
	{
		while (!RI)
			;
		RI = 0;
		p[i] = SBUF;
	}
	return n;
}

void _exit(int status)
{
	putchar(status);
	for (;;)
		;
}

void exit(int status)
{
	_exit(status);
}

void finished(void)
{
	static const char s[] = "@@FINISHED\n";
	write(1, s, sizeof(s) - 1);
	_exit(0);
}

void writehex(unsigned int code)
{
	static const char hex[] = "0123456789abcdef";
	int shift = sizeof(code) * 8 - 4;
	while (shift > 0 && (code >> shift) == 0)
		shift -= 4;
	for (;;)
	{
		write(1, &hex[(code >> shift) & 0xf], 1);
		if (shift == 0)
			break;
		shift -= 4;
	}
}

void fail(unsigned int code)
{
	static const char fail_msg[] = "@@FAIL 0x";
	write(1, fail_msg, sizeof(fail_msg) - 1);
	writehex(code);
	write(1, "\n", 1);
}

void main(void)
{
	SCON = 0x50;
	TMOD = 0x20;
	TH1 = 0xfd;
	TR1 = 1;
	TI = 1;
	_exit(ENTRY());
}
