/* $Id$ */
/*
 * Wave 12 Pascal runtime helpers: 3D dynamic arrays, native EM _gto
 * exception handling, TStringList, and SysUtils/StrUtils/Math/DateUtils/Dos builtins.
 */

#include <stdlib.h>
#include <fcntl.h>
#include <time.h>
#include <unistd.h>
#include "pc.h"

extern double _exp(double x);
extern double _log(double x);
extern double _cos(double x);
extern double _sqt(double x);
extern int _dalen(void *p);
extern void _daset(void **pp, int newlen, int elemsz);
extern void _daset2(void **pp, int n1, int n2, int elemsz);
extern void _pdecdate(double dt, int *y, int *m, int *d);
extern void _pdectime(double dt, int *h, int *m, int *s, int *ms);
extern int _pdow(double dt);
extern void _pws_begin(char *dst, int cap);
extern void _pws_real(double v, int width, int prec);
extern void _pws_end(void);
extern void _valr(const char *s, int slen, double *out, int *code);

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

static int fmt_uint(char *buf, unsigned long u, int base, int upper)
{
	char tmp[32];
	int n = 0, i;
	const char *digs = upper ? "0123456789ABCDEF" : "0123456789abcdef";
	do {
		tmp[n++] = digs[u % (unsigned long)base];
		u /= (unsigned long)base;
	} while (u != 0);
	for (i = 0; i < n; i++)
		buf[i] = tmp[n - 1 - i];
	return n;
}
/* === Wave 12 runtime helpers === */

extern void _gto(void *tarlb, void *descr);
extern void _hlt(int code);
extern double _pnow(void);
extern double _pencdate(int y, int m, int d);
extern double _rndr(void);

/* 3D dynamic array allocation */
void _daset3(void **pp, int n1, int n2, int n3, int elemsz)
{
	int oldn1, i;
	void **outer;

	if (!pp)
		return;
	oldn1 = _dalen(*pp);
	if (*pp && n1 < oldn1)
	{
		outer = (void **)*pp;
		for (i = n1; i < oldn1; i++)
		{
			if (outer[i])
			{
				int oldn2 = _dalen(outer[i]);
				int j;
				void **mid = (void **)outer[i];
				for (j = 0; j < oldn2; j++)
					_daset(&mid[j], 0, elemsz);
				_daset(&outer[i], 0, (int)sizeof(void *));
			}
		}
	}
	_daset(pp, n1, (int)sizeof(void *));
	if (*pp && n1 > 0)
	{
		outer = (void **)*pp;
		for (i = 0; i < n1; i++)
			_daset2(&outer[i], n2, n3, elemsz);
	}
}

/* Native EM _gto-based exception handling stack */
#define PEXC_MAX 32
struct pexc_frame {
	void *lb;
	void *descr;
};
static struct pexc_frame pexc_stack[PEXC_MAX];
static int pexc_sp = 0;
static char pexc_msg[256];

void _pexc_push(void *lb, void *descr)
{
	if (pexc_sp < PEXC_MAX)
	{
		pexc_stack[pexc_sp].lb = lb;
		pexc_stack[pexc_sp].descr = descr;
		pexc_sp++;
	}
}

void _pexc_pop(void)
{
	if (pexc_sp > 0)
		pexc_sp--;
}

void *_pexc_create(const char *src, int len)
{
	if (len < 0) len = 0;
	if (len > 255) len = 255;
	pexc_msg[0] = (char)len;
	if (len > 0 && src)
		da_copy(pexc_msg + 1, src, (size_t)len);
	return (void *)pexc_msg;
}

void *_pexc_cur(void)
{
	return (void *)pexc_msg;
}

void _pexc_raise(void *exc_ptr)
{
	if (exc_ptr && exc_ptr != (void *)pexc_msg)
	{
		const unsigned char *s = (const unsigned char *)exc_ptr;
		int len = (int)s[0];
		pexc_msg[0] = (char)len;
		if (len > 0)
			da_copy(pexc_msg + 1, (const char *)(s + 1), (size_t)len);
	}
	if (pexc_sp > 0)
	{
		struct pexc_frame f = pexc_stack[--pexc_sp];
		_gto(f.lb, f.descr);
	}
	_hlt(1);
}

void _pexc_reraise(void)
{
	_pexc_raise((void *)0);
}

/* TStringList runtime (field layout matches Pascal TStringListRec exactly) */
struct p_tsl {
	int count;
	int cap;
	unsigned char sorted;
	unsigned char strict_delim;
	unsigned char case_sens;
	unsigned char duplicates;
	unsigned char delimiter;
	char **items;
};

static int tsl_cmp(const unsigned char *a, const unsigned char *b, int cs)
{
	int la = (int)a[0], lb = (int)b[0];
	int n = la < lb ? la : lb;
	int i;
	for (i = 1; i <= n; i++)
	{
		int ca = a[i], cb = b[i];
		if (!cs)
		{
			if (ca >= 'A' && ca <= 'Z') ca += 32;
			if (cb >= 'A' && cb <= 'Z') cb += 32;
		}
		if (ca != cb)
			return ca - cb;
	}
	return la - lb;
}

void *_tsl_create(void)
{
	struct p_tsl *sl = (struct p_tsl *)malloc(sizeof(struct p_tsl));
	if (!sl)
		return (void *)0;
	da_zero((char *)sl, sizeof(struct p_tsl));
	sl->delimiter = ',';
	return (void *)sl;
}

void _tsl_clear(void *p)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i;
	if (!sl) return;
	for (i = 0; i < sl->count; i++)
		if (sl->items[i]) free(sl->items[i]);
	sl->count = 0;
}

void _tsl_free(void *p)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	if (!sl) return;
	_tsl_clear(sl);
	if (sl->items) free(sl->items);
	free(sl);
}

int _tsl_indexof(void *p, const char *s, int len)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	unsigned char key[256];
	int i;
	if (!sl) return -1;
	if (len < 0) len = 0;
	if (len > 255) len = 255;
	key[0] = (unsigned char)len;
	if (len > 0 && s) da_copy((char *)key + 1, s, (size_t)len);
	for (i = 0; i < sl->count; i++)
	{
		if (tsl_cmp((const unsigned char *)sl->items[i], key, (int)sl->case_sens) == 0)
			return i;
	}
	return -1;
}

int _tsl_find(void *p, const char *s, int len, int *idx)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	unsigned char key[256];
	int lo, hi;
	if (!sl) { if (idx) *idx = 0; return 0; }
	if (len < 0) len = 0;
	if (len > 255) len = 255;
	key[0] = (unsigned char)len;
	if (len > 0 && s) da_copy((char *)key + 1, s, (size_t)len);
	lo = 0;
	hi = sl->count - 1;
	while (lo <= hi)
	{
		int mid = lo + (hi - lo) / 2;
		int c = tsl_cmp((const unsigned char *)sl->items[mid], key, (int)sl->case_sens);
		if (c < 0) lo = mid + 1;
		else if (c > 0) hi = mid - 1;
		else { if (idx) *idx = mid; return 1; }
	}
	if (idx) *idx = lo;
	return 0;
}

void _tsl_sort(void *p)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i, j;
	if (!sl || sl->count < 2) return;
	for (i = 1; i < sl->count; i++)
	{
		char *key = sl->items[i];
		j = i - 1;
		while (j >= 0 && tsl_cmp((const unsigned char *)sl->items[j],
			(const unsigned char *)key, (int)sl->case_sens) > 0)
		{
			sl->items[j + 1] = sl->items[j];
			j--;
		}
		sl->items[j + 1] = key;
	}
}

int _tsl_add(void *p, const char *s, int len)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	char *item;
	int pos, i;
	if (!sl) return -1;
	if (len < 0) len = 0;
	if (len > 255) len = 255;
	if (sl->sorted)
	{
		if (_tsl_find(sl, s, len, &pos))
		{
			if (sl->duplicates == 0) /* dupIgnore */
				return pos;
		}
	}
	else
		pos = sl->count;
	if (sl->count >= sl->cap)
	{
		int ncap = sl->cap ? sl->cap * 2 : 16;
		char **ni = (char **)malloc((size_t)ncap * sizeof(char *));
		if (!ni) return -1;
		if (sl->items)
		{
			da_copy((char *)ni, (const char *)sl->items,
				(size_t)sl->count * sizeof(char *));
			free(sl->items);
		}
		sl->items = ni;
		sl->cap = ncap;
	}
	item = (char *)malloc((size_t)(len + 2));
	if (!item) return -1;
	item[0] = (char)len;
	if (len > 0 && s) da_copy(item + 1, s, (size_t)len);
	item[len + 1] = '\0';
	for (i = sl->count; i > pos; i--)
		sl->items[i] = sl->items[i - 1];
	sl->items[pos] = item;
	sl->count++;
	return pos;
}

void _tsl_delete(void *p, int idx)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i;
	if (!sl || idx < 0 || idx >= sl->count) return;
	if (sl->items[idx]) free(sl->items[idx]);
	for (i = idx; i < sl->count - 1; i++)
		sl->items[i] = sl->items[i + 1];
	sl->count--;
}

void _tsl_get(char *dst, int cap, void *p, int idx)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	if (!sl || idx < 0 || idx >= sl->count || !sl->items[idx])
	{
		dst[0] = 0;
		return;
	}
	{
		int len = (unsigned char)sl->items[idx][0];
		if (len > cap) len = cap;
		dst[0] = (char)len;
		if (len > 0) da_copy(dst + 1, sl->items[idx] + 1, (size_t)len);
	}
}

void _tsl_set(void *p, int idx, const char *s, int len)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	char *item;
	if (!sl || idx < 0 || idx >= sl->count) return;
	if (len < 0) len = 0;
	if (len > 255) len = 255;
	item = (char *)malloc((size_t)(len + 2));
	if (!item) return;
	item[0] = (char)len;
	if (len > 0 && s) da_copy(item + 1, s, (size_t)len);
	item[len + 1] = '\0';
	if (sl->items[idx]) free(sl->items[idx]);
	sl->items[idx] = item;
}

void _tsl_gettext(char *dst, int cap, void *p)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i, out = 0;
	if (!sl) { dst[0] = 0; return; }
	for (i = 0; i < sl->count && out < cap; i++)
	{
		int len = (unsigned char)sl->items[i][0];
		int k;
		for (k = 0; k < len && out < cap; k++)
			dst[1 + out++] = sl->items[i][1 + k];
		if (out < cap)
			dst[1 + out++] = '\n';
	}
	dst[0] = (char)out;
}

void _tsl_settext(void *p, const char *s, int len)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i = 0, start = 0;
	if (!sl) return;
	_tsl_clear(sl);
	while (i < len)
	{
		if (s[i] == '\r' || s[i] == '\n')
		{
			_tsl_add(sl, s + start, i - start);
			if (s[i] == '\r' && i + 1 < len && s[i + 1] == '\n')
				i++;
			i++;
			start = i;
		}
		else
			i++;
	}
	if (start < len)
		_tsl_add(sl, s + start, len - start);
}

void _tsl_getdelim(char *dst, int cap, void *p, int sep_ch)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i, out = 0;
	char sep;
	if (!sl) { dst[0] = 0; return; }
	sep = sep_ch ? (char)sep_ch : (char)sl->delimiter;
	for (i = 0; i < sl->count && out < cap; i++)
	{
		int len = (unsigned char)sl->items[i][0];
		int k;
		if (i > 0 && out < cap)
			dst[1 + out++] = sep;
		for (k = 0; k < len && out < cap; k++)
			dst[1 + out++] = sl->items[i][1 + k];
	}
	dst[0] = (char)out;
}

void _tsl_setdelim(void *p, const char *s, int len, int sep_ch)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	int i = 0;
	char sep;
	if (!sl) return;
	sep = sep_ch ? (char)sep_ch : (char)sl->delimiter;
	_tsl_clear(sl);
	if (sl->strict_delim)
	{
		int start = 0;
		for (i = 0; i <= len; i++)
		{
			if (i == len || s[i] == sep)
			{
				_tsl_add(sl, s + start, i - start);
				start = i + 1;
			}
		}
	}
	else
	{
		while (i < len)
		{
			int start;
			while (i < len && (s[i] == sep || s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n'))
				i++;
			if (i >= len) break;
			start = i;
			while (i < len && s[i] != sep && s[i] != ' ' && s[i] != '\t' && s[i] != '\r' && s[i] != '\n')
				i++;
			_tsl_add(sl, s + start, i - start);
		}
	}
}

void _tsl_load(void *p, const char *fn, int fnlen)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	char name[260];
	char buf[256];
	int fd, n, bpos = 0;
	if (!sl) return;
	if (fnlen > 255) fnlen = 255;
	if (fnlen > 0) da_copy(name, fn, (size_t)fnlen);
	name[fnlen] = '\0';
	_tsl_clear(sl);
	fd = open(name, O_RDONLY);
	if (fd < 0) return;
	for (;;)
	{
		char rbuf[256];
		int i;
		n = (int)read(fd, rbuf, sizeof(rbuf));
		if (n <= 0) break;
		for (i = 0; i < n; i++)
		{
			if (rbuf[i] == '\n')
			{
				if (bpos > 0 && buf[bpos - 1] == '\r')
					bpos--;
				_tsl_add(sl, buf, bpos);
				bpos = 0;
			}
			else if (bpos < 255)
				buf[bpos++] = rbuf[i];
		}
	}
	if (bpos > 0)
	{
		if (buf[bpos - 1] == '\r') bpos--;
		_tsl_add(sl, buf, bpos);
	}
	close(fd);
}

void _tsl_save(void *p, const char *fn, int fnlen)
{
	struct p_tsl *sl = (struct p_tsl *)p;
	char name[260];
	int fd, i;
	if (!sl) return;
	if (fnlen > 255) fnlen = 255;
	if (fnlen > 0) da_copy(name, fn, (size_t)fnlen);
	name[fnlen] = '\0';
	fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0666);
	if (fd < 0) return;
	for (i = 0; i < sl->count; i++)
	{
		int len = (unsigned char)sl->items[i][0];
		char nl = '\n';
		if (len > 0) (void)write(fd, sl->items[i] + 1, (size_t)len);
		(void)write(fd, &nl, 1);
	}
	close(fd);
}

/* Wave 12 string, conversion, math, date, and file builtins */

void _pinttobin(char *dst, int cap, int v, int digits)
{
	unsigned long u = (unsigned long)(unsigned int)v;
	char tmp[64];
	int n = 0, out = 0, i;
	if (digits < 1) digits = 1;
	if (digits > 64) digits = 64;
	do {
		tmp[n++] = (char)('0' + (u & 1UL));
		u >>= 1;
	} while (u != 0 && n < 64);
	while (n < digits && n < 64)
		tmp[n++] = '0';
	for (i = n - 1; i >= 0 && out < cap; i--)
		dst[1 + out++] = tmp[i];
	dst[0] = (char)out;
}

void _pdec2numb(char *dst, int cap, int v, int len, int base)
{
	unsigned long u = (unsigned long)(unsigned int)v;
	char tmp[64];
	int n = 0, out = 0, i;
	if (base < 2 || base > 36) base = 10;
	if (len > 64) len = 64;
	do {
		int d = (int)(u % (unsigned long)base);
		tmp[n++] = (char)(d < 10 ? ('0' + d) : ('A' + d - 10));
		u /= (unsigned long)base;
	} while (u != 0 && n < 64);
	while (n < len && n < 64)
		tmp[n++] = '0';
	for (i = n - 1; i >= 0 && out < cap; i--)
		dst[1 + out++] = tmp[i];
	dst[0] = (char)out;
}

int _phex2dec(const char *s, int len)
{
	unsigned long v = 0;
	int i = 0;
	while (i < len && (s[i] == ' ' || s[i] == '$')) i++;
	for (; i < len; i++)
	{
		int c = (unsigned char)s[i];
		int d;
		if (c >= '0' && c <= '9') d = c - '0';
		else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
		else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
		else break;
		v = (v << 4) | (unsigned long)d;
	}
	return (int)v;
}

void _prevstr(char *dst, int cap, const char *s, int len)
{
	int n = len < cap ? len : cap;
	int i;
	for (i = 0; i < n; i++)
		dst[1 + i] = s[len - 1 - i];
	dst[0] = (char)n;
}

void _pdelchars(char *dst, int cap, const char *s, int len, int ch)
{
	int i, out = 0;
	for (i = 0; i < len && out < cap; i++)
		if ((unsigned char)s[i] != (unsigned char)ch)
			dst[1 + out++] = s[i];
	dst[0] = (char)out;
}

void _ppadstr(char *dst, int cap, const char *s, int len, int width, int ch, int right)
{
	int out = 0, pad, i;
	if (width > cap) width = cap;
	pad = width - len;
	if (pad < 0) pad = 0;
	if (!right)
		for (i = 0; i < pad && out < cap; i++)
			dst[1 + out++] = (char)ch;
	for (i = 0; i < len && out < cap; i++)
		dst[1 + out++] = s[i];
	if (right)
		for (i = 0; i < pad && out < cap; i++)
			dst[1 + out++] = (char)ch;
	dst[0] = (char)out;
}

int _prpos(const char *sub, int sublen, const char *s, int slen)
{
	int i, k;
	if (sublen <= 0 || sublen > slen) return 0;
	for (i = slen - sublen; i >= 0; i--)
	{
		int ok = 1;
		for (k = 0; k < sublen; k++)
			if (s[i + k] != sub[k]) { ok = 0; break; }
		if (ok) return i + 1;
	}
	return 0;
}

int _pcountch(const char *s, int len, int ch)
{
	int i, c = 0;
	for (i = 0; i < len; i++)
		if ((unsigned char)s[i] == (unsigned char)ch) c++;
	return c;
}

int _pstrlen(const char *p)
{
	int n = 0;
	if (!p) return 0;
	while (p[n]) n++;
	return n;
}

void _pquotedstr(char *dst, int cap, const char *s, int len)
{
	int i, out = 0;
	if (out < cap) dst[1 + out++] = '\'';
	for (i = 0; i < len && out < cap; i++)
	{
		if (s[i] == '\'')
		{
			if (out + 2 <= cap) { dst[1 + out++] = '\''; dst[1 + out++] = '\''; }
		}
		else
			dst[1 + out++] = s[i];
	}
	if (out < cap) dst[1 + out++] = '\'';
	dst[0] = (char)out;
}

int _pcmptext(const char *a, int alen, const char *b, int blen, int cs)
{
	int n = alen < blen ? alen : blen;
	int i;
	for (i = 0; i < n; i++)
	{
		int ca = (unsigned char)a[i], cb = (unsigned char)b[i];
		if (!cs)
		{
			if (ca >= 'A' && ca <= 'Z') ca += 32;
			if (cb >= 'A' && cb <= 'Z') cb += 32;
		}
		if (ca != cb) return ca - cb;
	}
	return alen - blen;
}

void _pbool2str(char *dst, int cap, int b, int use_words)
{
	const char *s = use_words ? (b ? "True" : "False") : (b ? "-1" : "0");
	int n = 0;
	while (s[n] && n < cap) { dst[1 + n] = s[n]; n++; }
	dst[0] = (char)n;
}

int _pstr2bool(const char *s, int len)
{
	int i = 0;
	while (i < len && (s[i] == ' ' || s[i] == '\t')) i++;
	if (i >= len) return 0;
	if (s[i] == 't' || s[i] == 'T' || s[i] == '1' || s[i] == '-') return 1;
	return 0;
}

int _ptrystf(const char *s, int len, double *out)
{
	int code = 0;
	_valr(s, len, out, &code);
	return code == 0 ? 1 : 0;
}

double _pstfdef(const char *s, int len, double defval)
{
	double v = defval;
	int code = 0;
	_valr(s, len, &v, &code);
	return code == 0 ? v : defval;
}

void _pf2sf(char *dst, int cap, double v, int fmt, int prec, int digits)
{
	(void)fmt;
	(void)prec;
	_pws_begin(dst, cap);
	_pws_real(v, 0, digits >= 0 ? digits : 2);
	_pws_end();
}

double _pfmod(double a, double b)
{
	double q;
	if (b == 0.0) return 0.0;
	q = a / b;
	q = (q >= 0.0) ? (double)(long)q : -(double)(long)(-q);
	return a - q * b;
}

double _prandg(double mean, double stddev)
{
	double u1 = _rndr();
	double u2 = _rndr();
	if (u1 < 1e-12) u1 = 1e-12;
	return mean + stddev * _sqt(-2.0 * _log(u1)) * _cos(6.28318530717958647692 * u2);
}

int _ppopcnt(int v)
{
	unsigned int u = (unsigned int)v;
	int c = 0;
	while (u) { c += (int)(u & 1U); u >>= 1; }
	return c;
}

int _pswap16(int v)
{
	unsigned int u = (unsigned int)v & 0xFFFFU;
	return (int)(((u & 0xFFU) << 8) | ((u >> 8) & 0xFFU));
}

int _pswap32(int v)
{
	unsigned long u = (unsigned long)(unsigned int)v;
	if (sizeof(int) == 2)
		return _pswap16(v);
	return (int)(((u & 0xFFUL) << 24) | ((u & 0xFF00UL) << 8)
		| ((u >> 8) & 0xFF00UL) | ((u >> 24) & 0xFFUL));
}

int _pbigendian(void)
{
	int x = 1;
	return (*(unsigned char *)&x) == 0;
}

int _pntobe(int v)
{
	return _pbigendian() ? v : _pswap32(v);
}

int _pntole(int v)
{
	return _pbigendian() ? _pswap32(v) : v;
}

double _phypot(double x, double y)
{
	return _sqt(x * x + y * y);
}

double _pcosh(double x)
{
	double e = _exp(x);
	return 0.5 * (e + 1.0 / e);
}

double _psinh(double x)
{
	double e = _exp(x);
	return 0.5 * (e - 1.0 / e);
}

double _ptanh(double x)
{
	double e2 = _exp(2.0 * x);
	return (e2 - 1.0) / (e2 + 1.0);
}

double _plogn(double base, double x)
{
	return _log(x) / _log(base);
}

int _pisnan(double x)
{
	return x != x;
}

int _pisinf(double x)
{
	return (x == x) && ((x - x) != 0.0);
}

int _pisleap(int y)
{
	return ((y % 4 == 0) && (y % 100 != 0)) || (y % 400 == 0);
}

void _pgetdate(int *y, int *m, int *d, int *dow)
{
	double dt = _pnow();
	int yy = 1970, mm = 1, dd = 1;
	_pdecdate(dt, &yy, &mm, &dd);
	if (y) *y = yy;
	if (m) *m = mm;
	if (d) *d = dd;
	if (dow) *dow = _pdow(dt) - 1; /* Dos.GetDate: 0=Sun..6=Sat */
}

void _pgettime(int *h, int *m, int *s, int *s100)
{
	double dt = _pnow();
	int hh = 0, mm = 0, ss = 0, ms = 0;
	_pdectime(dt, &hh, &mm, &ss, &ms);
	if (h) *h = hh;
	if (m) *m = mm;
	if (s) *s = ss;
	if (s100) *s100 = ms / 10;
}

int _pdaysbetween(double a, double b)
{
	double diff = a - b;
	if (diff < 0.0) diff = -diff;
	return (int)diff;
}

int _pweeksinyear(int y)
{
	double jan1 = _pencdate(y, 1, 1);
	int dow = _pdow(jan1); /* 1=Sun, 5=Thu, 4=Wed */
	if (dow == 5 || (dow == 4 && _pisleap(y)))
		return 53;
	return 52;
}

double _pstr2date(const char *s, int len)
{
	int nums[3];
	int ni = 0, i = 0;
	nums[0] = 2000; nums[1] = 1; nums[2] = 1;
	while (i < len && ni < 3)
	{
		while (i < len && (s[i] < '0' || s[i] > '9')) i++;
		if (i >= len) break;
		{
			int v = 0;
			while (i < len && s[i] >= '0' && s[i] <= '9')
				v = v * 10 + (s[i++] - '0');
			nums[ni++] = v;
		}
	}
	if (nums[0] >= 100)
		return _pencdate(nums[0], nums[1], nums[2]);
	if (nums[2] >= 100)
		return _pencdate(nums[2], nums[0], nums[1]);
	return _pencdate(nums[0], nums[1], nums[2]);
}

double _pscandt(const char *fmt, int flen, const char *s, int slen)
{
	(void)fmt;
	(void)flen;
	return _pstr2date(s, slen);
}

struct p_timestamp {
	int year;
	int month;
	int day;
	int hour;
	int minute;
	int second;
	unsigned char datevalid;
	unsigned char timevalid;
};

void _pgetts(struct p_timestamp *ts)
{
	double dt = _pnow();
	int ms = 0;
	if (!ts) return;
	_pdecdate(dt, &ts->year, &ts->month, &ts->day);
	_pdectime(dt, &ts->hour, &ts->minute, &ts->second, &ms);
	ts->datevalid = 1;
	ts->timevalid = 1;
}

int _pclock(void)
{
	return (int)time((time_t *)0) * 1000;
}

void _ptxtnoop(int a, int b)
{
	(void)a;
	(void)b;
}

int _pfilesize(struct file *f)
{
	long cur, end;
	if (!f || f->ufd < 0) return 0;
	cur = (long)lseek(f->ufd, 0L, 1);
	end = (long)lseek(f->ufd, 0L, 2);
	if (cur >= 0) (void)lseek(f->ufd, cur, 0);
	if (end < 0) return 0;
	return (f->size > 0) ? (int)(end / f->size) : (int)end;
}

int _pfilepos(struct file *f)
{
	long cur;
	if (!f || f->ufd < 0) return 0;
	cur = (long)lseek(f->ufd, 0L, 1);
	if (cur < 0) return 0;
	return (f->size > 0) ? (int)(cur / f->size) : (int)cur;
}

void _pseek(struct file *f, int pos)
{
	long off;
	if (!f || f->ufd < 0) return;
	off = (long)pos * (f->size > 0 ? (long)f->size : 1L);
	(void)lseek(f->ufd, off, 0);
}

void _ptruncate(struct file *f)
{
	(void)f;
}

void _pgettmpfn(char *dst, int cap)
{
	static int tmp_seq = 0;
	char buf[32];
	int n = 0;
	const char *pfx = "/tmp/acktmp";
	while (pfx[n]) { buf[n] = pfx[n]; n++; }
	n += fmt_uint(buf + n, (unsigned long)(++tmp_seq), 10, 0);
	if (n > cap) n = cap;
	dst[0] = (char)n;
	if (n > 0) da_copy(dst + 1, buf, (size_t)n);
}

int _pexecproc(const char *cmd, int clen)
{
	(void)cmd;
	(void)clen;
	return 0;
}

void _pgetenv(char *dst, int cap, const char *name, int nlen)
{
	char key[260];
	char *val;
	int n = 0;
	if (nlen > 255) nlen = 255;
	if (nlen > 0) da_copy(key, name, (size_t)nlen);
	key[nlen] = '\0';
	val = getenv(key);
	if (!val) { dst[0] = 0; return; }
	while (val[n] && n < cap) { dst[1 + n] = val[n]; n++; }
	dst[0] = (char)n;
}

void _pmark(void **pp)
{
	if (pp) *pp = (void *)0;
}

void _prelease(void *p)
{
	(void)p;
}
