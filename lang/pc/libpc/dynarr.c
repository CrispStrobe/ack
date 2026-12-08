/* $Id$ */
/*
 * Dynamic array and Turbo/FPC compatibility runtime helpers for libpc.
 */

#include <stdlib.h>
#include <fcntl.h>
#include <time.h>
#include <unistd.h>
#include "pc.h"

extern double _exp(double x);
extern double _log(double x);
extern double _atn(double x);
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
	return (int)((unsigned long)time((time_t *)0) * 1000UL);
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
