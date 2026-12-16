/* $Id$ */
/*
 * Dynamic array and Turbo/FPC compatibility runtime helpers for libpc.
 */

#include <stdlib.h>
#include <fcntl.h>
#include <limits.h>
#include <time.h>
#include <unistd.h>
#include "pc.h"

extern double _exp(double x);
extern double _log(double x);
extern double _atn(double x);
extern double _sin(double x);
extern double _cos(double x);
extern double _sqt(double x);
extern void _wrc(int c, struct file *f);
extern int _rdc(struct file *f);
extern int _eln(struct file *f);
extern int _efl(struct file *f);
static int fmt_uint(char *buf, unsigned long u, int base, int upper);

static void da_zero(char *p, size_t n)
{
	while (n--)
		*p++ = 0;
}

static void da_copy(char *dst, const char *src, size_t n)
{
	if (dst < src)
	{
		while (n--)
			*dst++ = *src++;
	}
	else if (dst > src)
	{
		dst += n;
		src += n;
		while (n--)
			*--dst = *--src;
	}
}

/* Dynamic array layout: an 8-byte aligned header precedes element 0 so the
 * returned pointer is 8-byte aligned on all 16- and 32-bit targets.
 * The element count is stored in the first int of the header.
 */
#define DYNARR_HDR 8

int _dalen(void *p)
{
	if (!p)
		return 0;
	return *(int *)((char *)p - DYNARR_HDR);
}

void _daset(void **pp, int newlen, int elemsz)
{
	void *oldp = *pp;
	int oldlen = oldp ? *(int *)((char *)oldp - DYNARR_HDR) : 0;
	char *raw;
	void *newp;
	size_t nbytes, copybytes;

	if (elemsz <= 0)
		elemsz = 1;
	if (newlen <= 0)
	{
		if (oldp)
			free((char *)oldp - DYNARR_HDR);
		*pp = (void *)0;
		return;
	}
	if (newlen == oldlen && oldp)
		return;

	nbytes = (size_t)newlen * (size_t)elemsz;
	raw = (char *)malloc(DYNARR_HDR + nbytes);
	if (!raw)
		return;
	*(int *)raw = newlen;
	newp = raw + DYNARR_HDR;

	if (oldp && oldlen > 0)
	{
		int keep = (oldlen < newlen) ? oldlen : newlen;
		copybytes = (size_t)keep * (size_t)elemsz;
		da_copy((char *)newp, (const char *)oldp, copybytes);
		if (nbytes > copybytes)
			da_zero((char *)newp + copybytes, nbytes - copybytes);
		free((char *)oldp - DYNARR_HDR);
	}
	else
	{
		da_zero((char *)newp, nbytes);
	}
	*pp = newp;
}

void _daset2(void **pp, int n1, int n2, int elemsz)
{
	int oldn1 = _dalen(*pp);
	void **arr;
	int i;

	if (oldn1 > n1 && *pp)
	{
		arr = (void **)*pp;
		for (i = (n1 > 0 ? n1 : 0); i < oldn1; i++)
			_daset(&arr[i], 0, elemsz);
	}
	_daset(pp, n1, (int)sizeof(void *));
	if (n1 > 0 && *pp)
	{
		arr = (void **)*pp;
		for (i = 0; i < n1; i++)
			_daset(&arr[i], n2, elemsz);
	}
}

void _pfillchar(void *p, int count, int val)
{
	char *cp = (char *)p;
	char b = (char)(val & 0xff);
	while (count-- > 0)
		*cp++ = b;
}

void _pmove(void *src, void *dst, int count)
{
	if (count > 0)
		da_copy((char *)dst, (const char *)src, (size_t)count);
}

int _tlowc(int c)
{
	if (c >= 'A' && c <= 'Z')
		return c - 'A' + 'a';
	return c;
}

void _tlows(char *dst, int cap, char *s, int len)
{
	int i, n = (len < cap) ? len : cap;
	for (i = 0; i < n; i++)
		dst[i + 1] = (char)_tlowc((unsigned char)s[i]);
	dst[0] = (char)n;
}

void _tups(char *dst, int cap, char *s, int len)
{
	int i, n = (len < cap) ? len : cap;
	for (i = 0; i < n; i++)
	{
		int c = (unsigned char)s[i];
		if (c >= 'a' && c <= 'z')
			c = c - 'a' + 'A';
		dst[i + 1] = (char)c;
	}
	dst[0] = (char)n;
}

int _sti(char *s, int len)
{
	int i = 0, neg = 0, val = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '+' || s[i] == '-'))
	{
		if (s[i] == '-')
			neg = 1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		val = val * 10 + (s[i] - '0');
		i++;
	}
	return neg ? -val : val;
}

int _pfloor(double x)
{
	int i = (int)x;
	if ((double)i > x)
		i--;
	return i;
}

int _pceil(double x)
{
	int i = (int)x;
	if ((double)i < x)
		i++;
	return i;
}

double _ppow(double base, double ex)
{
	if (ex == 0.0)
		return 1.0;
	if (base == 0.0)
		return 0.0;
	if (base > 0.0)
		return _exp(ex * _log(base));
	{
		int ei = (int)ex;
		if ((double)ei == ex)
		{
			double r = _exp(ex * _log(-base));
			return (ei & 1) ? -r : r;
		}
	}
	return 0.0;
}

int _gettick(void)
{
	unsigned long milliseconds = (unsigned long)time((time_t *)0) * 1000UL;
	unsigned int ticks = (unsigned int)(milliseconds & UINT_MAX);

	/* Preserve the low word without a checked out-of-range signed cast. */
	if (ticks > INT_MAX)
		return -1 - (int)(UINT_MAX - ticks);
	return (int)ticks;
}

int _stidef(char *s, int len, int defval)
{
	int i = 0, neg = 0, val = 0, digits = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '+' || s[i] == '-'))
	{
		if (s[i] == '-')
			neg = 1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		val = val * 10 + (s[i] - '0');
		digits++;
		i++;
	}
	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (!digits || i < len)
		return defval;
	return neg ? -val : val;
}

double _pfrac(double x)
{
	if (x >= 2147483647.0 || x <= -2147483647.0)
		return 0.0;
	return x - (double)(long)x;
}

double _pint(double x)
{
	if (x >= 2147483647.0 || x <= -2147483647.0)
		return x;
	return (double)(long)x;
}

double _patan2(double y, double x)
{
	double pi = 3.14159265358979323846;
	if (x > 0.0)
		return _atn(y / x);
	if (x < 0.0)
		return (y >= 0.0) ? _atn(y / x) + pi : _atn(y / x) - pi;
	if (y > 0.0)
		return pi * 0.5;
	if (y < 0.0)
		return -pi * 0.5;
	return 0.0;
}

double _plog10(double x)
{
	return _log(x) / 2.30258509299404568402;
}

double _plog2(double x)
{
	return _log(x) / 0.69314718055994530942;
}

void _perase(struct file *f)
{
	char *name;
	if (!f)
		return;
	name = _pasg_name(f);
	if (!name)
		name = f->fname;
	if ((f->flags & 0377) == MAGIC)
		_cls(f);
	if (name)
		(void)unlink(name);
}

void _papp(struct file *f)
{
	char *name = _pasg_name(f);
	int fd;

	if (!name)
	{
		_cre(0, f);
		return;
	}
	_curfil = f;
	f->fname = name;
	_cls(f);
	fd = open(name, 1);
	if (fd < 0)
		fd = creat(name, 0644);
	else
		(void)lseek(fd, (long)0, 2);
	if (fd < 0)
		_trp(EREWR);
	f->ufd = fd;
	f->buflen = PC_BUFLEN;
	f->size = 1;
	f->ptr = f->bufadr;
	f->flags = WRBIT | EOFBIT | ELNBIT | TXTBIT | MAGIC;
	f->count = f->buflen;
}

void _pgetmem(void **pp, int n)
{
	if (!pp)
		return;
	if (n <= 0)
		n = 1;
	*pp = malloc((size_t)n);
}

void _pfreemem(void **pp)
{
	if (!pp)
		return;
	if (*pp)
	{
		free(*pp);
		*pp = 0;
	}
}

int _ttrysti(char *s, int len, int *out)
{
	int i = 0, neg = 0, val = 0, digits = 0;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '+' || s[i] == '-'))
	{
		if (s[i] == '-')
			neg = 1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		val = val * 10 + (s[i] - '0');
		digits++;
		i++;
	}
	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (!digits || i < len)
		return 0;
	*out = neg ? -val : val;
	return 1;
}

int _pfileexists(char *s, int len)
{
	char buf[260];
	int n = len, fd;
	if (n < 0) n = 0;
	if (n > 255) n = 255;
	da_copy(buf, s, (size_t)n);
	buf[n] = '\0';
	fd = open(buf, 0);
	if (fd >= 0)
	{
		(void)close(fd);
		return 1;
	}
	return 0;
}

int _pbsf(int v)
{
	unsigned int u = (unsigned int)v;
	int i = 0;
	if (u == 0)
		return 255;
	while ((u & 1U) == 0)
	{
		u >>= 1;
		i++;
	}
	return i;
}

int _pbsr(int v)
{
	unsigned int u = (unsigned int)v;
	int i = 0;
	if (u == 0)
		return 255;
	while (u > 1U)
	{
		u >>= 1;
		i++;
	}
	return i;
}

void _pfillword(void *p, int count, int val)
{
	unsigned short *wp = (unsigned short *)p;
	unsigned short v = (unsigned short)val;
	while (count-- > 0)
		*wp++ = v;
}

void _pclrscr(void)
{
	static const char seq[] = "\033[2J\033[H";
	(void)write(1, seq, 7);
}

void _pgotoxy(int x, int y)
{
	char buf[32];
	int pos = 0;
	if (x < 1) x = 1;
	if (y < 1) y = 1;
	buf[pos++] = '\033';
	buf[pos++] = '[';
	pos += fmt_uint(buf + pos, (unsigned long)y, 10, 0);
	buf[pos++] = ';';
	pos += fmt_uint(buf + pos, (unsigned long)x, 10, 0);
	buf[pos++] = 'H';
	(void)write(1, buf, (size_t)pos);
}

int _tposex(char *sub, int sublen, char *s, int slen, int offset)
{
	int i, j;
	if (offset < 1) offset = 1;
	if (sublen <= 0 || offset - 1 + sublen > slen)
		return 0;
	for (i = offset - 1; i + sublen <= slen; i++)
	{
		for (j = 0; j < sublen; j++)
			if (s[i + j] != sub[j])
				break;
		if (j == sublen)
			return i + 1;
	}
	return 0;
}

void _pitoh(char *dst, int cap, int val, int digits)
{
	static const char hex[] = "0123456789ABCDEF";
	unsigned long u = (unsigned long)(unsigned int)val;
	char tmp[24];
	int n = 0, i, out = 0;

	if (digits < 1)
		digits = 1;
	if (digits > 16)
		digits = 16;
	do {
		tmp[n++] = hex[(int)(u & 15UL)];
		u >>= 4;
	} while (u != 0 && n < 20);
	while (n < digits && n < 20)
		tmp[n++] = '0';
	for (i = n - 1; i >= 0 && out < cap; i--)
		dst[1 + out++] = tmp[i];
	dst[0] = (char)out;
}

static int fmt_uint(char *buf, unsigned long u, int base, int upper)
{
	const char *digs = upper ? "0123456789ABCDEF" : "0123456789abcdef";
	char rev[32];
	int n = 0, i;
	do {
		rev[n++] = digs[(int)(u % (unsigned long)base)];
		u /= (unsigned long)base;
	} while (u != 0 && n < 30);
	for (i = 0; i < n; i++)
		buf[i] = rev[n - 1 - i];
	return n;
}

static int fmt_float_fixed(char *buf, double v, int prec)
{
	int pos = 0, neg = 0, i;
	double scale = 1.0, ip, fp;
	unsigned long iv;

	if (prec < 0)
		prec = 6;
	if (prec > 12)
		prec = 12;
	if (v < 0.0)
	{
		neg = 1;
		v = -v;
	}
	for (i = 0; i < prec; i++)
		scale *= 10.0;
	v += 0.5 / scale;
	if (neg)
		buf[pos++] = '-';
	if (v >= 4294967295.0)
	{
		/* Fallback to scientific notation for very large magnitudes */
		int ex = 0;
		while (v >= 10.0) { v *= 0.1; ex++; }
		pos += fmt_float_fixed(buf + pos, v, prec);
		buf[pos++] = 'E';
		buf[pos++] = '+';
		pos += fmt_uint(buf + pos, (unsigned long)ex, 10, 0);
		return pos;
	}
	iv = (unsigned long)v;
	ip = (double)iv;
	fp = v - ip;
	pos += fmt_uint(buf + pos, iv, 10, 0);
	if (prec > 0)
	{
		buf[pos++] = '.';
		for (i = 0; i < prec; i++)
		{
			int d;
			fp *= 10.0;
			d = (int)fp;
			if (d < 0) d = 0;
			if (d > 9) d = 9;
			buf[pos++] = (char)('0' + d);
			fp -= (double)d;
		}
	}
	return pos;
}

void _pfts(char *dst, int cap, double v)
{
	char buf[64];
	int n = fmt_float_fixed(buf, v, 6);
	int dot = -1, i;
	for (i = 0; i < n; i++)
		if (buf[i] == '.') { dot = i; break; }
	if (dot >= 0)
	{
		while (n > dot + 1 && buf[n - 1] == '0')
			n--;
		if (n == dot + 1)
			n--;
	}
	if (n > cap)
		n = cap;
	da_copy(dst + 1, buf, (size_t)n);
	dst[0] = (char)n;
}

double _pstf(char *s, int len)
{
	int i = 0, neg = 0, eneg = 0, expv = 0;
	double val = 0.0, frac = 0.1;

	while (i < len && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < len && (s[i] == '+' || s[i] == '-'))
	{
		if (s[i] == '-') neg = 1;
		i++;
	}
	while (i < len && s[i] >= '0' && s[i] <= '9')
	{
		val = val * 10.0 + (double)(s[i] - '0');
		i++;
	}
	if (i < len && s[i] == '.')
	{
		i++;
		while (i < len && s[i] >= '0' && s[i] <= '9')
		{
			val += (double)(s[i] - '0') * frac;
			frac *= 0.1;
			i++;
		}
	}
	if (i < len && (s[i] == 'e' || s[i] == 'E'))
	{
		i++;
		if (i < len && (s[i] == '+' || s[i] == '-'))
		{
			if (s[i] == '-') eneg = 1;
			i++;
		}
		while (i < len && s[i] >= '0' && s[i] <= '9')
		{
			expv = expv * 10 + (s[i] - '0');
			i++;
		}
		while (expv-- > 0)
			val = eneg ? val * 0.1 : val * 10.0;
	}
	return neg ? -val : val;
}

void _ptrim(char *dst, int cap, char *s, int len)
{
	int a = 0, b = len, n;
	while (a < b && (unsigned char)s[a] <= ' ')
		a++;
	while (b > a && (unsigned char)s[b - 1] <= ' ')
		b--;
	n = b - a;
	if (n > cap) n = cap;
	if (n > 0) da_copy(dst + 1, s + a, (size_t)n);
	dst[0] = (char)n;
}

void _ptriml(char *dst, int cap, char *s, int len)
{
	int a = 0, n;
	while (a < len && (unsigned char)s[a] <= ' ')
		a++;
	n = len - a;
	if (n > cap) n = cap;
	if (n > 0) da_copy(dst + 1, s + a, (size_t)n);
	dst[0] = (char)n;
}

void _ptrimr(char *dst, int cap, char *s, int len)
{
	int b = len, n;
	while (b > 0 && (unsigned char)s[b - 1] <= ' ')
		b--;
	n = b;
	if (n > cap) n = cap;
	if (n > 0) da_copy(dst + 1, s, (size_t)n);
	dst[0] = (char)n;
}

void _pstrch(char *dst, int cap, int ch, int count)
{
	int i, n = count;
	if (n < 0) n = 0;
	if (n > cap) n = cap;
	for (i = 0; i < n; i++)
		dst[1 + i] = (char)ch;
	dst[0] = (char)n;
}

void _pdupe(char *dst, int cap, char *s, int len, int count)
{
	int out = 0, i;
	if (count <= 0 || len <= 0)
	{
		dst[0] = 0;
		return;
	}
	for (i = 0; i < count && out < cap; i++)
	{
		int chunk = len;
		if (out + chunk > cap) chunk = cap - out;
		da_copy(dst + 1 + out, s, (size_t)chunk);
		out += chunk;
	}
	dst[0] = (char)out;
}

void _pnumb2usa(char *dst, int cap, char *s, int len)
{
	int start = 0, end = len, out = 0, i, digits;

	if (start < end && (s[start] == '+' || s[start] == '-'))
	{
		if (out < cap) dst[1 + out++] = s[start];
		start++;
	}
	for (i = start; i < end; i++)
		if (s[i] < '0' || s[i] > '9')
			break;
	digits = i - start;
	for (i = 0; i < digits && out < cap; i++)
	{
		if (i > 0 && ((digits - i) % 3) == 0 && out < cap)
			dst[1 + out++] = ',';
		if (out < cap)
			dst[1 + out++] = s[start + i];
	}
	for (i = start + digits; i < end && out < cap; i++)
		dst[1 + out++] = s[i];
	dst[0] = (char)out;
}

double _pnow(void)
{
	/* TDateTime: days since 1899-12-30; Unix epoch 1970-01-01 is 25569.0 */
	return 25569.0 + (double)time((time_t *)0) / 86400.0;
}

double _pencdate(int y, int m, int d)
{
	/* Civil date to Delphi/FPC TDateTime serial day number */
	int a = (14 - m) / 12;
	int yy = y + 4800 - a;
	int mm = m + 12 * a - 3;
	long jdn = d + (153L * mm + 2L) / 5L + 365L * yy + yy / 4L - yy / 100L + yy / 400L - 32045L;
	return (double)(jdn - 2415019L);
}

/* FPC/Delphi SysUtils.Format(fmt, [args...]) stack-safe state machine.
 * Uses scalar calls (_pfmt_begin / _pfmt_int / _pfmt_real / _pfmt_char /
 * _pfmt_str / _pfmt_end) so argument passing is completely independent of
 * target struct alignment across all 16- and 32-bit ACK platforms.
 */
#define PFMT_MAX_ARGS  24
#define PFMT_MAX_DEPTH 4

struct pfmt_val {
	int tag; /* 0=int, 1=real, 2=char, 3=str */
	int ival;
	double fval;
	char *sptr;
};

struct pfmt_ctx {
	char *dst;
	int cap;
	char *fmt;
	int fmtlen;
	int nargs;
	struct pfmt_val args[PFMT_MAX_ARGS];
};

static struct pfmt_ctx pfmt_stk[PFMT_MAX_DEPTH];
static int pfmt_sp = 0;

void _pfmt_begin(char *dst, int cap, char *fmt, int fmtlen)
{
	struct pfmt_ctx *c;
	if (pfmt_sp >= PFMT_MAX_DEPTH)
		pfmt_sp = PFMT_MAX_DEPTH - 1;
	c = &pfmt_stk[pfmt_sp++];
	c->dst = dst;
	c->cap = cap;
	c->fmt = fmt;
	c->fmtlen = fmtlen;
	c->nargs = 0;
}

void _pfmt_int(int v)
{
	struct pfmt_ctx *c;
	if (pfmt_sp <= 0) return;
	c = &pfmt_stk[pfmt_sp - 1];
	if (c->nargs < PFMT_MAX_ARGS)
	{
		c->args[c->nargs].tag = 0;
		c->args[c->nargs].ival = v;
		c->nargs++;
	}
}

void _pfmt_real(double v)
{
	struct pfmt_ctx *c;
	if (pfmt_sp <= 0) return;
	c = &pfmt_stk[pfmt_sp - 1];
	if (c->nargs < PFMT_MAX_ARGS)
	{
		c->args[c->nargs].tag = 1;
		c->args[c->nargs].fval = v;
		c->nargs++;
	}
}

void _pfmt_char(int ch)
{
	struct pfmt_ctx *c;
	if (pfmt_sp <= 0) return;
	c = &pfmt_stk[pfmt_sp - 1];
	if (c->nargs < PFMT_MAX_ARGS)
	{
		c->args[c->nargs].tag = 2;
		c->args[c->nargs].ival = ch;
		c->nargs++;
	}
}

void _pfmt_str(char *s, int len)
{
	struct pfmt_ctx *c;
	if (pfmt_sp <= 0) return;
	c = &pfmt_stk[pfmt_sp - 1];
	if (c->nargs < PFMT_MAX_ARGS)
	{
		c->args[c->nargs].tag = 3;
		c->args[c->nargs].sptr = s;
		c->args[c->nargs].ival = len;
		c->nargs++;
	}
}

static int pfmt_get_int(struct pfmt_ctx *c, int idx)
{
	if (idx < 0 || idx >= c->nargs) return 0;
	if (c->args[idx].tag == 1) return (int)c->args[idx].fval;
	return c->args[idx].ival;
}

static double pfmt_get_real(struct pfmt_ctx *c, int idx)
{
	if (idx < 0 || idx >= c->nargs) return 0.0;
	if (c->args[idx].tag == 1) return c->args[idx].fval;
	return (double)c->args[idx].ival;
}

void _pfmt_end(void)
{
	struct pfmt_ctx *c;
	int i = 0, out = 0, argi = 0;

	if (pfmt_sp <= 0)
		return;
	c = &pfmt_stk[--pfmt_sp];

	while (i < c->fmtlen && out < c->cap)
	{
		int left = 0, zpad = 0, width = 0, prec = -1, spec, idx;
		char tmp[128];
		char *src = tmp;
		int slen = 0, pad, k;

		if (c->fmt[i] != '%')
		{
			c->dst[1 + out++] = c->fmt[i++];
			continue;
		}
		i++;
		if (i < c->fmtlen && c->fmt[i] == '%')
		{
			c->dst[1 + out++] = '%';
			i++;
			continue;
		}
		/* Optional explicit index: %0: */
		{
			int save = i, num = 0, has = 0;
			while (i < c->fmtlen && c->fmt[i] >= '0' && c->fmt[i] <= '9')
			{
				num = num * 10 + (c->fmt[i++] - '0');
				has = 1;
			}
			if (has && i < c->fmtlen && c->fmt[i] == ':')
			{
				argi = num;
				i++;
			}
			else
				i = save;
		}
		if (i < c->fmtlen && c->fmt[i] == '-')
		{
			left = 1;
			i++;
		}
		if (i < c->fmtlen && c->fmt[i] == '0')
		{
			zpad = 1;
			i++;
		}
		if (i < c->fmtlen && c->fmt[i] == '*')
		{
			width = pfmt_get_int(c, argi++);
			i++;
		}
		else
		{
			while (i < c->fmtlen && c->fmt[i] >= '0' && c->fmt[i] <= '9')
				width = width * 10 + (c->fmt[i++] - '0');
		}
		if (i < c->fmtlen && c->fmt[i] == '.')
		{
			i++;
			prec = 0;
			if (i < c->fmtlen && c->fmt[i] == '*')
			{
				prec = pfmt_get_int(c, argi++);
				i++;
			}
			else
			{
				while (i < c->fmtlen && c->fmt[i] >= '0' && c->fmt[i] <= '9')
					prec = prec * 10 + (c->fmt[i++] - '0');
			}
		}
		if (i >= c->fmtlen)
			break;
		spec = (unsigned char)c->fmt[i++];
		idx = argi++;

		switch (spec)
		{
		case 'd':
		case 'D':
		{
			int v = pfmt_get_int(c, idx);
			unsigned long u;
			if (v < 0)
			{
				tmp[slen++] = '-';
				u = (unsigned long)(-(long)v);
			}
			else
				u = (unsigned long)(long)v;
			if (prec > 0)
			{
				char dbuf[32];
				int dn = fmt_uint(dbuf, u, 10, 0);
				while (dn < prec && slen < 100)
				{
					tmp[slen++] = '0';
					prec--;
				}
				da_copy(tmp + slen, dbuf, (size_t)dn);
				slen += dn;
			}
			else
				slen += fmt_uint(tmp + slen, u, 10, 0);
			break;
		}
		case 'u':
		case 'U':
		{
			unsigned long u = (unsigned long)(unsigned int)pfmt_get_int(c, idx);
			slen = fmt_uint(tmp, u, 10, 0);
			break;
		}
		case 'x':
		case 'X':
		case 'p':
		case 'P':
		{
			unsigned long u = (unsigned long)(unsigned int)pfmt_get_int(c, idx);
			int upper = (spec == 'X' || spec == 'P');
			char hbuf[32];
			int hn = fmt_uint(hbuf, u, 16, upper);
			if (prec > hn)
			{
				for (k = 0; k < prec - hn && slen < 100; k++)
					tmp[slen++] = '0';
			}
			da_copy(tmp + slen, hbuf, (size_t)hn);
			slen += hn;
			break;
		}
		case 'f':
		case 'F':
		case 'n':
		case 'N':
		case 'm':
		case 'M':
		{
			double v = pfmt_get_real(c, idx);
			slen = fmt_float_fixed(tmp, v, prec < 0 ? 2 : prec);
			break;
		}
		case 'e':
		case 'E':
		{
			double v = pfmt_get_real(c, idx);
			int neg = 0, ex = 0;
			if (v < 0.0) { neg = 1; v = -v; }
			if (v != 0.0)
			{
				while (v >= 10.0) { v *= 0.1; ex++; }
				while (v < 1.0) { v *= 10.0; ex--; }
			}
			if (neg) tmp[slen++] = '-';
			slen += fmt_float_fixed(tmp + slen, v, prec < 0 ? 6 : prec);
			tmp[slen++] = (spec == 'e') ? 'e' : 'E';
			if (ex < 0) { tmp[slen++] = '-'; ex = -ex; }
			else tmp[slen++] = '+';
			if (ex < 10) tmp[slen++] = '0';
			slen += fmt_uint(tmp + slen, (unsigned long)ex, 10, 0);
			break;
		}
		case 'g':
		case 'G':
		{
			double v = pfmt_get_real(c, idx);
			int dot = -1;
			slen = fmt_float_fixed(tmp, v, prec < 0 ? 6 : prec);
			for (k = 0; k < slen; k++)
				if (tmp[k] == '.') { dot = k; break; }
			if (dot >= 0)
			{
				while (slen > dot + 1 && tmp[slen - 1] == '0') slen--;
				if (slen == dot + 1) slen--;
			}
			break;
		}
		case 's':
		case 'S':
			if (idx >= 0 && idx < c->nargs)
			{
				if (c->args[idx].tag == 3)
				{
					src = c->args[idx].sptr;
					slen = c->args[idx].ival;
				}
				else if (c->args[idx].tag == 2)
				{
					tmp[0] = (char)c->args[idx].ival;
					slen = 1;
				}
				else if (c->args[idx].tag == 0)
					slen = fmt_uint(tmp, (unsigned long)(unsigned int)c->args[idx].ival, 10, 0);
			}
			if (prec >= 0 && slen > prec)
				slen = prec;
			break;
		case 'c':
		case 'C':
			if (idx >= 0 && idx < c->nargs)
			{
				if (c->args[idx].tag == 3 && c->args[idx].ival > 0)
					tmp[0] = c->args[idx].sptr[0];
				else
					tmp[0] = (char)pfmt_get_int(c, idx);
				slen = 1;
			}
			break;
		default:
			tmp[0] = (char)spec;
			slen = 1;
			break;
		}

		pad = (width > slen) ? (width - slen) : 0;
		if (!left && pad > 0)
		{
			char pc = (zpad && spec != 's' && spec != 'S') ? '0' : ' ';
			if (pc == '0' && slen > 0 && src[0] == '-')
			{
				if (out < c->cap) c->dst[1 + out++] = '-';
				src++;
				slen--;
			}
			for (k = 0; k < pad && out < c->cap; k++)
				c->dst[1 + out++] = pc;
		}
		for (k = 0; k < slen && out < c->cap; k++)
			c->dst[1 + out++] = src[k];
		if (left && pad > 0)
		{
			for (k = 0; k < pad && out < c->cap; k++)
				c->dst[1 + out++] = ' ';
		}
	}
	c->dst[0] = (char)out;
}

/* Open-array parameter wrapper for passing static arrays to `array of T`. */
void *_dawrap(void *src, int len, int elemsz)
{
	char *raw;
	size_t nbytes;

	if (len <= 0)
		return (void *)0;
	if (elemsz <= 0)
		elemsz = 1;
	nbytes = (size_t)len * (size_t)elemsz;
	raw = (char *)malloc(DYNARR_HDR + nbytes);
	if (!raw)
		return (void *)0;
	*(int *)raw = len;
	da_copy(raw + DYNARR_HDR, (const char *)src, nbytes);
	return (void *)(raw + DYNARR_HDR);
}

void _daunwrap(void *p, void *dst, int len, int elemsz)
{
	if (!p)
		return;
	if (dst && len > 0 && elemsz > 0)
	{
		int plen = *(int *)((char *)p - DYNARR_HDR);
		int n = (plen < len) ? plen : len;
		if (n > 0)
			da_copy((char *)dst, (const char *)p, (size_t)n * (size_t)elemsz);
	}
	free((char *)p - DYNARR_HDR);
}

void _dafree(void *p)
{
	if (p)
		free((char *)p - DYNARR_HDR);
}

/* ISO 10206 / FPC WriteStr(dst, ...) and formatted Str(x[:w[:d]], dst). */
#define PWS_MAX_DEPTH 4

struct pws_ctx {
	char *dst;
	int cap;
	int out;
};

static struct pws_ctx pws_stk[PWS_MAX_DEPTH];
static int pws_sp = 0;

static void pws_emit_padded(struct pws_ctx *c, const char *s, int len, int width)
{
	int pad = (width > len) ? (width - len) : 0;
	int k;
	for (k = 0; k < pad && c->out < c->cap; k++)
		c->dst[1 + c->out++] = ' ';
	for (k = 0; k < len && c->out < c->cap; k++)
		c->dst[1 + c->out++] = s[k];
}

void _pws_begin(char *dst, int cap)
{
	struct pws_ctx *c;
	if (pws_sp >= PWS_MAX_DEPTH)
		pws_sp = PWS_MAX_DEPTH - 1;
	c = &pws_stk[pws_sp++];
	c->dst = dst;
	c->cap = cap;
	c->out = 0;
}

void _pws_int(int v, int width)
{
	struct pws_ctx *c;
	char buf[32];
	int pos = 0;
	unsigned long u;
	if (pws_sp <= 0) return;
	c = &pws_stk[pws_sp - 1];
	if (v < 0)
	{
		buf[pos++] = '-';
		u = (unsigned long)(-(long)v);
	}
	else
		u = (unsigned long)(long)v;
	pos += fmt_uint(buf + pos, u, 10, 0);
	pws_emit_padded(c, buf, pos, width);
}

void _pws_real(double v, int width, int prec)
{
	struct pws_ctx *c;
	char buf[64];
	int pos = 0;
	if (pws_sp <= 0) return;
	c = &pws_stk[pws_sp - 1];
	if (prec >= 0)
	{
		pos = fmt_float_fixed(buf, v, prec);
	}
	else
	{
		int neg = 0, ex = 0;
		double av = v;
		if (av < 0.0) { neg = 1; av = -av; }
		if (av != 0.0)
		{
			while (av >= 10.0) { av *= 0.1; ex++; }
			while (av < 1.0) { av *= 10.0; ex--; }
		}
		if (neg) buf[pos++] = '-';
		else buf[pos++] = ' ';
		pos += fmt_float_fixed(buf + pos, av, 6);
		buf[pos++] = 'E';
		if (ex < 0) { buf[pos++] = '-'; ex = -ex; }
		else buf[pos++] = '+';
		if (ex < 10) buf[pos++] = '0';
		pos += fmt_uint(buf + pos, (unsigned long)ex, 10, 0);
	}
	pws_emit_padded(c, buf, pos, width);
}

void _pws_bool(int b, int width)
{
	struct pws_ctx *c;
	const char *s = b ? "TRUE" : "FALSE";
	int len = b ? 4 : 5;
	if (pws_sp <= 0) return;
	c = &pws_stk[pws_sp - 1];
	pws_emit_padded(c, s, len, width);
}

void _pws_char(int ch, int width)
{
	struct pws_ctx *c;
	char b = (char)ch;
	if (pws_sp <= 0) return;
	c = &pws_stk[pws_sp - 1];
	pws_emit_padded(c, &b, 1, width);
}

void _pws_str(char *s, int len, int width)
{
	struct pws_ctx *c;
	if (pws_sp <= 0) return;
	c = &pws_stk[pws_sp - 1];
	pws_emit_padded(c, s, len, width);
}

void _pws_end(void)
{
	struct pws_ctx *c;
	if (pws_sp <= 0) return;
	c = &pws_stk[--pws_sp];
	c->dst[0] = (char)c->out;
}

/* ISO 10206 / FPC ReadStr(src, v1, v2, ...). */
struct prs_ctx {
	char *src;
	int len;
	int pos;
};

static struct prs_ctx prs_cur;

void _prs_begin(char *s, int len)
{
	prs_cur.src = s;
	prs_cur.len = len;
	prs_cur.pos = 0;
}

int _prs_int(void)
{
	int neg = 0, val = 0;
	while (prs_cur.pos < prs_cur.len && (unsigned char)prs_cur.src[prs_cur.pos] <= ' ')
		prs_cur.pos++;
	if (prs_cur.pos < prs_cur.len && (prs_cur.src[prs_cur.pos] == '+' || prs_cur.src[prs_cur.pos] == '-'))
	{
		if (prs_cur.src[prs_cur.pos] == '-') neg = 1;
		prs_cur.pos++;
	}
	while (prs_cur.pos < prs_cur.len && prs_cur.src[prs_cur.pos] >= '0' && prs_cur.src[prs_cur.pos] <= '9')
	{
		val = val * 10 + (prs_cur.src[prs_cur.pos] - '0');
		prs_cur.pos++;
	}
	return neg ? -val : val;
}

double _prs_real(void)
{
	int neg = 0, eneg = 0, expv = 0;
	double val = 0.0, frac = 0.1;
	while (prs_cur.pos < prs_cur.len && (unsigned char)prs_cur.src[prs_cur.pos] <= ' ')
		prs_cur.pos++;
	if (prs_cur.pos < prs_cur.len && (prs_cur.src[prs_cur.pos] == '+' || prs_cur.src[prs_cur.pos] == '-'))
	{
		if (prs_cur.src[prs_cur.pos] == '-') neg = 1;
		prs_cur.pos++;
	}
	while (prs_cur.pos < prs_cur.len && prs_cur.src[prs_cur.pos] >= '0' && prs_cur.src[prs_cur.pos] <= '9')
	{
		val = val * 10.0 + (double)(prs_cur.src[prs_cur.pos] - '0');
		prs_cur.pos++;
	}
	if (prs_cur.pos < prs_cur.len && prs_cur.src[prs_cur.pos] == '.')
	{
		prs_cur.pos++;
		while (prs_cur.pos < prs_cur.len && prs_cur.src[prs_cur.pos] >= '0' && prs_cur.src[prs_cur.pos] <= '9')
		{
			val += (double)(prs_cur.src[prs_cur.pos] - '0') * frac;
			frac *= 0.1;
			prs_cur.pos++;
		}
	}
	if (prs_cur.pos < prs_cur.len && (prs_cur.src[prs_cur.pos] == 'e' || prs_cur.src[prs_cur.pos] == 'E'))
	{
		prs_cur.pos++;
		if (prs_cur.pos < prs_cur.len && (prs_cur.src[prs_cur.pos] == '+' || prs_cur.src[prs_cur.pos] == '-'))
		{
			if (prs_cur.src[prs_cur.pos] == '-') eneg = 1;
			prs_cur.pos++;
		}
		while (prs_cur.pos < prs_cur.len && prs_cur.src[prs_cur.pos] >= '0' && prs_cur.src[prs_cur.pos] <= '9')
		{
			expv = expv * 10 + (prs_cur.src[prs_cur.pos] - '0');
			prs_cur.pos++;
		}
		while (expv-- > 0)
			val = eneg ? val * 0.1 : val * 10.0;
	}
	return neg ? -val : val;
}

int _prs_char(void)
{
	if (prs_cur.pos < prs_cur.len)
		return (unsigned char)prs_cur.src[prs_cur.pos++];
	return 0;
}

void _prs_str(char *dst, int cap)
{
	int n = prs_cur.len - prs_cur.pos;
	if (n < 0) n = 0;
	if (n > cap) n = cap;
	if (n > 0)
		da_copy(dst + 1, prs_cur.src + prs_cur.pos, (size_t)n);
	prs_cur.pos += n;
	dst[0] = (char)n;
}

int _prs_bool(void)
{
	char c;
	while (prs_cur.pos < prs_cur.len && (unsigned char)prs_cur.src[prs_cur.pos] <= ' ')
		prs_cur.pos++;
	if (prs_cur.pos >= prs_cur.len)
		return 0;
	c = prs_cur.src[prs_cur.pos];
	if (c == 't' || c == 'T')
	{
		while (prs_cur.pos < prs_cur.len && ((prs_cur.src[prs_cur.pos] >= 'a' && prs_cur.src[prs_cur.pos] <= 'z')
		       || (prs_cur.src[prs_cur.pos] >= 'A' && prs_cur.src[prs_cur.pos] <= 'Z')))
			prs_cur.pos++;
		return 1;
	}
	if (c == 'f' || c == 'F')
	{
		while (prs_cur.pos < prs_cur.len && ((prs_cur.src[prs_cur.pos] >= 'a' && prs_cur.src[prs_cur.pos] <= 'z')
		       || (prs_cur.src[prs_cur.pos] >= 'A' && prs_cur.src[prs_cur.pos] <= 'Z')))
			prs_cur.pos++;
		return 0;
	}
	return 0;
}

/* Date/time helpers (SysUtils / DateUtils). */
double _pdate(void)
{
	double n = _pnow();
	return (double)(long)n;
}

double _ptime(void)
{
	double n = _pnow();
	return n - (double)(long)n;
}

int _pdow(double dt)
{
	long d = (long)dt;
	int r = (int)(((d - 1L) % 7L + 7L) % 7L);
	return r + 1; /* 1=Sunday .. 7=Saturday */
}

void _pdecdate(double dt, int *y, int *m, int *d)
{
	long jdn = (long)dt + 2415019L;
	long l = jdn + 68569L;
	long n = (4L * l) / 146097L;
	long i, j, dd, mm, yy;

	l = l - (146097L * n + 3L) / 4L;
	i = (4000L * (l + 1L)) / 1461001L;
	l = l - (1461L * i) / 4L + 31L;
	j = (80L * l) / 2447L;
	dd = l - (2447L * j) / 80L;
	l = j / 11L;
	mm = j + 2L - 12L * l;
	yy = 100L * (n - 49L) + i + l;
	if (y) *y = (int)yy;
	if (m) *m = (int)mm;
	if (d) *d = (int)dd;
}

double _penctime(int h, int m, int s, int ms)
{
	return ((double)h * 3600.0 + (double)m * 60.0 + (double)s + (double)ms * 0.001) / 86400.0;
}

void _pdectime(double dt, int *h, int *m, int *s, int *ms)
{
	double f = dt - (double)(long)dt;
	long tot;
	if (f < 0.0) f = -f;
	tot = (long)(f * 86400000.0 + 0.5);
	if (tot >= 86400000L) tot = 86399999L;
	if (ms) *ms = (int)(tot % 1000L);
	tot /= 1000L;
	if (s) *s = (int)(tot % 60L);
	tot /= 60L;
	if (m) *m = (int)(tot % 60L);
	if (h) *h = (int)(tot / 60L);
}

static void dt_put_num(char *dst, int cap, int *out, int v, int digits)
{
	char tmp[16];
	int n = fmt_uint(tmp, (unsigned long)(v < 0 ? 0 : v), 10, 0);
	int k;
	for (k = n; k < digits && *out < cap; k++)
		dst[1 + (*out)++] = '0';
	for (k = 0; k < n && *out < cap; k++)
		dst[1 + (*out)++] = tmp[k];
}

static void dt_put_str(char *dst, int cap, int *out, const char *s)
{
	while (*s && *out < cap)
		dst[1 + (*out)++] = *s++;
}

void _pfmtdt(char *dst, int cap, char *fmt, int fmtlen, double dt)
{
	static const char *dow3[] = { "", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat" };
	static const char *dowf[] = { "", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday" };
	static const char *mon3[] = { "", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" };
	static const char *monf[] = { "", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December" };
	int y, mo, d, h, mi, s, ms, dow;
	int i = 0, out = 0;

	_pdecdate(dt, &y, &mo, &d);
	_pdectime(dt, &h, &mi, &s, &ms);
	dow = _pdow(dt);

	while (i < fmtlen && out < cap)
	{
		char ch = fmt[i];
		char lo = (ch >= 'A' && ch <= 'Z') ? (char)(ch + 32) : ch;
		int run = 0;

		if (ch == '\'' || ch == '"')
		{
			char q = ch;
			i++;
			while (i < fmtlen && fmt[i] != q && out < cap)
				dst[1 + out++] = fmt[i++];
			if (i < fmtlen && fmt[i] == q)
				i++;
			continue;
		}
		if (lo == 'y' || lo == 'm' || lo == 'd' || lo == 'h' || lo == 'n' || lo == 's' || lo == 'z')
		{
			while (i + run < fmtlen)
			{
				char c2 = fmt[i + run];
				char l2 = (c2 >= 'A' && c2 <= 'Z') ? (char)(c2 + 32) : c2;
				if (l2 != lo) break;
				run++;
			}
			i += run;
			if (lo == 'y')
				dt_put_num(dst, cap, &out, run <= 2 ? (y % 100) : y, run <= 2 ? 2 : 4);
			else if (lo == 'm')
			{
				if (run >= 4 && mo >= 1 && mo <= 12) dt_put_str(dst, cap, &out, monf[mo]);
				else if (run == 3 && mo >= 1 && mo <= 12) dt_put_str(dst, cap, &out, mon3[mo]);
				else dt_put_num(dst, cap, &out, mo, run >= 2 ? 2 : 1);
			}
			else if (lo == 'd')
			{
				if (run >= 4 && dow >= 1 && dow <= 7) dt_put_str(dst, cap, &out, dowf[dow]);
				else if (run == 3 && dow >= 1 && dow <= 7) dt_put_str(dst, cap, &out, dow3[dow]);
				else dt_put_num(dst, cap, &out, d, run >= 2 ? 2 : 1);
			}
			else if (lo == 'h')
				dt_put_num(dst, cap, &out, h, run >= 2 ? 2 : 1);
			else if (lo == 'n')
				dt_put_num(dst, cap, &out, mi, run >= 2 ? 2 : 1);
			else if (lo == 's')
				dt_put_num(dst, cap, &out, s, run >= 2 ? 2 : 1);
			else if (lo == 'z')
				dt_put_num(dst, cap, &out, ms, run >= 3 ? 3 : 1);
			continue;
		}
		dst[1 + out++] = ch;
		i++;
	}
	dst[0] = (char)out;
}

/* Additional Math & System helpers. */
double _pasin(double x)
{
	double pi2 = 1.57079632679489661923;
	if (x >= 1.0) return pi2;
	if (x <= -1.0) return -pi2;
	return _atn(x / _sqt(1.0 - x * x));
}

double _pacos(double x)
{
	return 1.57079632679489661923 - _pasin(x);
}

double _ptan(double x)
{
	return _sin(x) / _cos(x);
}

double _pintpow(double base, int ex)
{
	double r = 1.0;
	int neg = 0;
	unsigned int e;
	if (ex < 0)
	{
		neg = 1;
		e = (unsigned int)(-(long)ex);
	}
	else
		e = (unsigned int)ex;
	while (e > 0)
	{
		if (e & 1U)
			r *= base;
		base *= base;
		e >>= 1;
	}
	return neg ? (1.0 / r) : r;
}

double _psum_r(double *a, int n)
{
	double s = 0.0;
	int i;
	if (!a) return 0.0;
	for (i = 0; i < n; i++)
		s += a[i];
	return s;
}

int _psum_i(int *a, int n)
{
	int s = 0, i;
	if (!a) return 0;
	for (i = 0; i < n; i++)
		s += a[i];
	return s;
}

void _pfilldword(void *p, int count, int val)
{
	int *ip = (int *)p;
	while (count-- > 0)
		*ip++ = val;
}

void _prename(struct file *f, char *s, int len)
{
	char *oldn;
	char newn[260];
	char buf[256];
	int n = len, fd1, fd2, r;

	if (!f) return;
	oldn = _pasg_name(f);
	if (!oldn) oldn = f->fname;
	if (!oldn) return;
	if ((f->flags & 0377) == MAGIC)
		_cls(f);
	if (n < 0) n = 0;
	if (n > 255) n = 255;
	da_copy(newn, s, (size_t)n);
	newn[n] = '\0';
	fd1 = open(oldn, 0);
	if (fd1 < 0) return;
	fd2 = creat(newn, 0644);
	if (fd2 < 0) { (void)close(fd1); return; }
	while ((r = read(fd1, buf, sizeof(buf))) > 0)
		(void)write(fd2, buf, (size_t)r);
	(void)close(fd1);
	(void)close(fd2);
	(void)unlink(oldn);
	_pasn(f, newn, n);
}

int _pkeypressed(void)
{
	return 0;
}

void _pdelay(int ms)
{
	(void)ms;
}

/* Wave 11 helpers: unpacked char array I/O, assignment & comparison,
 * PChar(ShortString), integer **, ReadKey, dynamic array Copy/Concat,
 * real Val, and StringReplace.
 */
void _wrca(int nchars, int *arr, struct file *f)
{
	int i;
	for (i = 0; i < nchars; i++)
		_wrc(arr[i] & 0377, f);
}

void _wsca(int w, int nchars, int *arr, struct file *f)
{
	int i;
	if (w > nchars)
	{
		for (i = 0; i < w - nchars; i++)
			_wrc(' ', f);
	}
	if (w > 0 && w < nchars)
		nchars = w;
	for (i = 0; i < nchars; i++)
		_wrc(arr[i] & 0377, f);
}

void _pws_ca(int *arr, int nchars, int width)
{
	struct pws_ctx *c;
	int i, pad;
	if (pws_sp <= 0) return;
	c = &pws_stk[pws_sp - 1];
	pad = (width > nchars) ? (width - nchars) : 0;
	for (i = 0; i < pad && c->out < c->cap; i++)
		c->dst[1 + c->out++] = ' ';
	for (i = 0; i < nchars && c->out < c->cap; i++)
		c->dst[1 + c->out++] = (char)(arr[i] & 0377);
}

void _rdca(int nchars, int *arr, struct file *f)
{
	int i = 0;
	while (i < nchars && !_efl(f) && !_eln(f))
		arr[i++] = _rdc(f) & 0377;
	while (i < nchars)
		arr[i++] = ' ';
}

void _rdpa(int nchars, char *arr, struct file *f)
{
	int i = 0;
	while (i < nchars && !_efl(f) && !_eln(f))
		arr[i++] = (char)(_rdc(f) & 0377);
	while (i < nchars)
		arr[i++] = ' ';
}

void _asnca(int *dst, int dst_len, const char *src, int src_len)
{
	int i;
	for (i = 0; i < dst_len; i++)
		dst[i] = (i < src_len) ? ((unsigned char)src[i]) : ' ';
}

void _asnpca(char *dst, int dst_len, const char *src, int src_len)
{
	int i;
	for (i = 0; i < dst_len; i++)
		dst[i] = (i < src_len) ? src[i] : ' ';
}

void _asncac(int *dst, int dst_len, int ch)
{
	int i;
	if (dst_len > 0)
		dst[0] = ch & 0377;
	for (i = 1; i < dst_len; i++)
		dst[i] = ' ';
}

void _asntca(char *dst, int cap, const int *src, int src_len)
{
	int n = src_len, i;
	if (n < 0) n = 0;
	if (n > cap) n = cap;
	dst[0] = (char)n;
	for (i = 0; i < n; i++)
		dst[1 + i] = (char)(src[i] & 0377);
}

int _cmpca(const int *a, int alen, const int *b, int blen)
{
	int i, n = (alen < blen) ? alen : blen;
	for (i = 0; i < n; i++)
	{
		int ca = a[i] & 0377;
		int cb = b[i] & 0377;
		if (ca != cb)
			return (ca < cb) ? -1 : 1;
	}
	for (; i < alen; i++)
	{
		int ca = a[i] & 0377;
		if (ca != ' ') return (ca < ' ') ? -1 : 1;
	}
	for (; i < blen; i++)
	{
		int cb = b[i] & 0377;
		if (' ' != cb) return (' ' < cb) ? -1 : 1;
	}
	return 0;
}

int _cmpcas(const int *a, int alen, const char *b, int blen)
{
	int i, n = (alen < blen) ? alen : blen;
	for (i = 0; i < n; i++)
	{
		int ca = a[i] & 0377;
		int cb = (unsigned char)b[i];
		if (ca != cb)
			return (ca < cb) ? -1 : 1;
	}
	for (; i < alen; i++)
	{
		int ca = a[i] & 0377;
		if (ca != ' ') return (ca < ' ') ? -1 : 1;
	}
	for (; i < blen; i++)
	{
		int cb = (unsigned char)b[i];
		if (' ' != cb) return (' ' < cb) ? -1 : 1;
	}
	return 0;
}

char *_pchar(const char *tstr)
{
	static char bufs[4][260];
	static int idx = 0;
	char *b = bufs[idx];
	int len;
	idx = (idx + 1) & 3;
	if (!tstr)
	{
		b[0] = '\0';
		return b;
	}
	len = (unsigned char)tstr[0];
	if (len > 255) len = 255;
	if (len > 0)
		da_copy(b, tstr + 1, (size_t)len);
	b[len] = '\0';
	return b;
}

int _powi(int base, int ex)
{
	int r = 1;
	if (ex < 0)
		return 0;
	while (ex > 0)
	{
		if (ex & 1)
			r *= base;
		base *= base;
		ex >>= 1;
	}
	return r;
}

int _preadkey(void)
{
	unsigned char c = 0;
	if (read(0, &c, 1) == 1)
		return (int)c;
	return 0;
}

void *_dacopy(void *arr, int elsz, int start, int count)
{
	int len = _dalen(arr);
	char *blk;
	if (start < 0) start = 0;
	if (start >= len || count <= 0)
		count = 0;
	else if (start + count > len)
		count = len - start;
	if (count == 0)
		return (void *)0;
	blk = (char *)malloc((size_t)DYNARR_HDR + (size_t)count * (size_t)elsz);
	if (!blk)
		return (void *)0;
	da_zero(blk, DYNARR_HDR);
	*(int *)blk = count;
	da_copy(blk + DYNARR_HDR, (const char *)arr + (size_t)start * (size_t)elsz,
		(size_t)count * (size_t)elsz);
	return (void *)(blk + DYNARR_HDR);
}

void *_daconcat(void *a, void *b, int elsz)
{
	int la = _dalen(a);
	int lb = _dalen(b);
	int tot = la + lb;
	char *blk;
	if (tot <= 0)
		return (void *)0;
	blk = (char *)malloc((size_t)DYNARR_HDR + (size_t)tot * (size_t)elsz);
	if (!blk)
		return (void *)0;
	da_zero(blk, DYNARR_HDR);
	*(int *)blk = tot;
	if (la > 0)
		da_copy(blk + DYNARR_HDR, (const char *)a, (size_t)la * (size_t)elsz);
	if (lb > 0)
		da_copy(blk + DYNARR_HDR + (size_t)la * (size_t)elsz, (const char *)b,
			(size_t)lb * (size_t)elsz);
	return (void *)(blk + DYNARR_HDR);
}

void _valr(const char *s, int slen, double *out, int *code)
{
	int i = 0, ok = 0;
	while (i < slen && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (i < slen && (s[i] == '+' || s[i] == '-'))
		i++;
	while (i < slen && s[i] >= '0' && s[i] <= '9') { ok = 1; i++; }
	if (i < slen && s[i] == '.')
	{
		i++;
		while (i < slen && s[i] >= '0' && s[i] <= '9') { ok = 1; i++; }
	}
	if (ok && i < slen && (s[i] == 'e' || s[i] == 'E'))
	{
		i++;
		if (i < slen && (s[i] == '+' || s[i] == '-')) i++;
		ok = 0;
		while (i < slen && s[i] >= '0' && s[i] <= '9') { ok = 1; i++; }
	}
	while (i < slen && (s[i] == ' ' || s[i] == '\t'))
		i++;
	if (!ok || i < slen)
	{
		if (out) *out = 0.0;
		if (code) *code = (i < slen) ? (i + 1) : 1;
		return;
	}
	if (out) *out = _pstf((char *)s, slen);
	if (code) *code = 0;
}

void _pstrrep(char *dst, int cap, const char *src, int slen,
	const char *oldp, int olen, const char *newp, int nlen, int flags)
{
	int i = 0, out = 0, done = 0;
	int repl_all = (flags & 1);
	int ign_case = (flags & 2);
	while (i < slen && out < cap)
	{
		int match = 0;
		if (!done && olen > 0 && i + olen <= slen)
		{
			int k;
			match = 1;
			for (k = 0; k < olen; k++)
			{
				int c1 = (unsigned char)src[i + k];
				int c2 = (unsigned char)oldp[k];
				if (ign_case)
				{
					if (c1 >= 'A' && c1 <= 'Z') c1 += 32;
					if (c2 >= 'A' && c2 <= 'Z') c2 += 32;
				}
				if (c1 != c2) { match = 0; break; }
			}
		}
		if (match)
		{
			int k;
			for (k = 0; k < nlen && out < cap; k++)
				dst[1 + out++] = newp[k];
			i += olen;
			if (!repl_all) done = 1;
		}
		else
			dst[1 + out++] = src[i++];
	}
	dst[0] = (char)out;
}
