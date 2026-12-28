#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <sys/time.h>
#include <time.h>

/* Exercise the same conversion at chosen instants without changing the clock. */
#define gettimeofday controlled_gettimeofday
#define k32_GetSystemTimeAsFileTime controlled_filetime
#include "../../../plat/win32/libsys/gettimeofday.c"
#undef gettimeofday
#undef k32_GetSystemTimeAsFileTime

static unsigned long long sample;

void controlled_filetime(WIN32_FILETIME* clock)
{
	clock->low = (DWORD)sample;
	clock->high = (DWORD)(sample >> 32);
}

static int matches(unsigned long long ticks, time_t seconds, suseconds_t usec)
{
	struct timeval tv;
	sample = ticks;
	return controlled_gettimeofday(&tv, 0) == 0 &&
	    tv.tv_sec == seconds && tv.tv_usec == usec;
}

static int out_of_range(unsigned long long ticks)
{
	struct timeval tv = {42, 17};
	struct timezone tz = {5, 1};
	sample = ticks;
	errno = 0;
	return controlled_gettimeofday(&tv, &tz) == -1 && errno == ERANGE &&
	    tv.tv_sec == 42 && tv.tv_usec == 17 && tz.tz_minuteswest == 5 && tz.tz_dsttime == 1;
}

int main(void)
{
	const unsigned long long epoch = 116444736000000000ULL;
	const unsigned long long half_range = 2147483648ULL * 10000000ULL;
	struct timeval tv;
	struct timezone tz = {5, 1};
	time_t stored;
	time_t now;

	if (gettimeofday(&tv, &tz) != 0 || tv.tv_sec <= 0 ||
	    tv.tv_usec < 0 || tv.tv_usec >= 1000000L ||
	    tz.tz_minuteswest != 0 || tz.tz_dsttime != 0)
		return 1;
	now = time(&stored);
	if (now <= 0 || now != stored)
		return 2;
	if (!matches(epoch, 0, 0) || !matches(epoch - 1, -1, 999999) ||
	    !matches(epoch + 12345678, 1, 234567))
		return 3;
	if (!matches(epoch - half_range, LONG_MIN, 0) ||
	    !matches(epoch + half_range - 1, LONG_MAX, 999999) ||
	    !out_of_range(epoch - half_range - 1) || !out_of_range(epoch + half_range))
		return 4;
	tz.tz_minuteswest = 5;
	tz.tz_dsttime = 1;
	if (gettimeofday(0, &tz) != 0 || tz.tz_minuteswest != 0 || tz.tz_dsttime != 0)
		return 5;
	puts("UTC clock ok");
	return 0;
}
