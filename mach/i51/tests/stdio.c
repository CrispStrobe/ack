/* Console stdio on the i51 platforms (ACKCONF_WANT_STDIO_BUFFERING 0 in
 * their <ack/plat.h>): unbuffered streams, setvbuf, return values, and
 * exit through the atexit functions (the last one reports the end), all
 * small enough for the parts with 8 KB of code and 256 bytes of xdata.
 * The formatter's output is checked on the host (tests/inttypes). */
#include <stdio.h>
#include <stdlib.h>
#include "test.h"

static char order;

static void last(void)
{
	ASSERT(order == 1);
	finished();
}

static void first(void)
{
	ASSERT(order == 0);
	order = 1;
}

int main(void)
{
	ASSERT(setvbuf(stdout, NULL, _IOFBF, 16) == EOF); /* no buffers */
	ASSERT(setvbuf(stdout, NULL, _IONBF, 0) == 0);
	ASSERT(putchar('o') == 'o' && fputc('k', stdout) == 'k');
	ASSERT(puts("") == 1 && !ferror(stdout));
	ASSERT(printf("%5.3d|%-3X\n", 7, 255) == 10);
	ASSERT(atexit(last) == 0 && atexit(first) == 0);
	return 0;
}
