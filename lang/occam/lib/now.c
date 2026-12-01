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
#elif defined(__i51)
#include <unistd.h>

/* The i51 monitor has no advancing clock. */
long now(void)
{
	write(2, "NOW\n", 4);
	_exit(71);
	return 0;
}
#elif defined(__pc86) || defined(__z80bench)
#include <stdio.h>
#include <stdlib.h>

long now(void)
{
#ifdef __pc86
	fputs("Occam NOW is unavailable on pc86\n", stderr);
#else
	fputs("Occam NOW is unavailable on z80bench\n", stderr);
#endif
	abort();
	return 0;
}
#elif defined(__rpi)
#include <stdio.h>
#include <stdlib.h>

/* This bare VideoCore runtime has no advancing clock service. */
long now(void)
{
	fputs("Occam NOW is unavailable on rpi\n", stderr);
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
