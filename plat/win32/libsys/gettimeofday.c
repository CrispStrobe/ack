/* $Source$
 * $State$
 * $Revision$
 */

#include <errno.h>
#include <limits.h>
#include <unistd.h>
#include "win32.h"

#define TICKS_PER_SECOND 10000000ULL
#define UNIX_EPOCH_FILETIME_SECONDS 11644473600LL

int gettimeofday(struct timeval* tv, struct timezone* tz)
{
	if (tv)
	{
		WIN32_FILETIME clock;
		unsigned long long ticks;
		long long seconds;

		k32_GetSystemTimeAsFileTime(&clock);
		ticks = ((unsigned long long)clock.high << 32) | clock.low;
		/* Split at the whole-second boundary before changing epochs. */
		seconds = (long long)(ticks / TICKS_PER_SECOND) - UNIX_EPOCH_FILETIME_SECONDS;
		if (seconds < LONG_MIN || seconds > LONG_MAX)
		{
			errno = ERANGE;
			return -1;
		}
		tv->tv_sec = (time_t)seconds;
		tv->tv_usec = (suseconds_t)((ticks % TICKS_PER_SECOND) / 10ULL);
	}
	if (tz)
	{
		tz->tz_minuteswest = 0;
		tz->tz_dsttime = 0;
	}
	return 0;
}
