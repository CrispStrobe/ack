/* $Source$
 * $State$
 * $Revision$
 */

#include <unistd.h>

/*
 * The Pascal date/time builtins and time() link against gettimeofday().  This
 * port does not import a kernel32 clock yet, so return -1: no clock is
 * available, rather than leaving the link unresolved.
 */

int gettimeofday(struct timeval* tv, struct timezone* tz)
{
	(void)tv;
	(void)tz;
	return -1;
}
