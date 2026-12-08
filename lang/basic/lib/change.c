#include "lib.h"

void _chg_s2a(String *s, void *arr, int isint)
{
	int len = s ? s->strlength : 0;
	int i;

	if (isint)
	{
		int *ip = (int *)arr;
		ip[0] = len;
		for (i = 0; i < len; i++)
			ip[i + 1] = (unsigned char)s->strval[i];
	}
	else
	{
		double *dp = (double *)arr;
		dp[0] = (double)len;
		for (i = 0; i < len; i++)
			dp[i + 1] = (double)(unsigned char)s->strval[i];
	}
}

void _chg_a2s(void *arr, int isint, String **sp)
{
	int len;
	int i;
	char *buf;
	String *s;

	if (isint)
		len = ((int *)arr)[0];
	else
		len = (int)((double *)arr)[0];
	if (len < 0)
		len = 0;
	if (len > MAXSTRING)
		len = MAXSTRING;

	buf = salloc((unsigned)(len + 1));
	for (i = 0; i < len; i++)
	{
		int ch = isint ? ((int *)arr)[i + 1] : (int)((double *)arr)[i + 1];
		buf[i] = (char)(ch & 0xff);
	}
	buf[len] = '\0';
	s = _newstr(buf);
	sfree(buf);
	if (*sp)
		_decstr(*sp);
	*sp = s;
}
