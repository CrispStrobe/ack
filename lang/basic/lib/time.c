#include <stdio.h>
#include <time.h>
#include "lib.h"

double _timer(void)
{
	time_t t;
	struct tm* tm;

	t = time((time_t*)0);
	if (t == (time_t)-1)
		return 0.0;
	tm = gmtime(&t);
	if (!tm)
		return (double)((unsigned long)t % 86400UL);
	return (double)(tm->tm_hour * 3600L + tm->tm_min * 60L + tm->tm_sec);
}

String* _times(void)
{
	time_t t;
	struct tm* tm;
	char buf[16];

	t = time((time_t*)0);
	if (t != (time_t)-1 && (tm = gmtime(&t)) != 0)
		sprintf(buf, "%02d:%02d:%02d", tm->tm_hour, tm->tm_min, tm->tm_sec);
	else
		sprintf(buf, "00:00:00");
	return _newstr(buf);
}

String* _dates(void)
{
	time_t t;
	struct tm* tm;
	char buf[16];

	t = time((time_t*)0);
	if (t != (time_t)-1 && (tm = gmtime(&t)) != 0)
		sprintf(buf, "%02d-%02d-%04d", tm->tm_mon + 1, tm->tm_mday, tm->tm_year + 1900);
	else
		sprintf(buf, "01-01-1970");
	return _newstr(buf);
}

int _csrlin(void)
{
	return 1;
}
