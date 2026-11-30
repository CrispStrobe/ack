/* $Id$ */
#include <time.h>
long now(void)
{
	extern int deadlock;

	deadlock = 0;
	return time((long *) 0);
}
