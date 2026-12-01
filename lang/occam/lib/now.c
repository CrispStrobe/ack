/* $Id$ */
#ifdef __cpm
#include <stdio.h>
#include <stdlib.h>

/* CP/M 2.2 has no clock service in this runtime. Its C time() placeholder
 * cannot implement Occam timers: fail explicitly instead of polling zero. */
long now(void)
{
	fputs("Occam NOW is unavailable on CP/M\n", stderr);
	abort();
	return 0;
}
#else
#include <time.h>
long now(void)
{
	extern int deadlock;

	deadlock = 0;
	return time((long *) 0);
}
#endif
