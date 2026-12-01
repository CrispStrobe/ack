/* Console stdio on the i51 platforms (ACKCONF_WANT_STDIO_BUFFERING 0 in
 * their <ack/plat.h>): unbuffered streams, setvbuf and return values,
 * small enough for the parts with 8 KB of code and 256 bytes of xdata.
 * The formatter's output is checked on the host (tests/inttypes); exit
 * through atexit by scripts/test-exit-callbacks.py. */
#include <stdio.h>
#include "test.h"

int main(void)
{
	ASSERT(setvbuf(stdout, NULL, _IOFBF, 16) == EOF); /* no buffers */
	ASSERT(setvbuf(stdout, NULL, _IONBF, 0) == 0);
	ASSERT(putchar('o') == 'o' && fputc('k', stdout) == 'k');
	ASSERT(puts("") == 1 && !ferror(stdout));
	ASSERT(printf("%5.3d|%-3X\n", 7, 255) == 10);
	finished();
	return 0;
}
