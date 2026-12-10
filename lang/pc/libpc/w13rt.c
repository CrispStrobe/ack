/* $Id$ */
/*
 * Wave 13 Pascal runtime helpers: set cardinality, ISO 10206 string
 * comparisons, boolean read, FormatFloat, FillWord/CompareByte,
 * TStringList extras, TList, string.Split/Join, DateUtils/SysUtils/Dos helpers.
 */

#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>
#include "pc.h"

extern int _dalen(void *p);
extern void _daset(void **pp, int newlen, int elemsz);
extern void _pdecdate(double dt, int *y, int *m, int *d);
extern int _pweeksinyear(int y);
extern int _pisleapyear(int y);
extern void _pws_begin(char *dst, int cap);
extern void _pws_real(double v, int width, int prec);
extern void _pws_end(void);
extern int _tsl_add(void *p, const char *s, int slen);
extern void _tsl_setdelim(void *p, const char *s, int slen);
extern void _tsl_get(void *p, int idx, char *dst, int cap);
extern void _rf(struct file *f);
extern void _skipsp(struct file *f);
extern void _incpt(struct file *f);
extern int _pdoserr;

static void w13_copy(char *dst, const char *src, size_t n)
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

static void w13_zero(char *p, size_t n)
{
	while (n--)
		*p++ = 0;
}

/* Set cardinality (ISO 10206 card(s) & PopCnt(set)) */
int _psetcnt(const void *p, int nbytes)
{
	const unsigned char *b = (const unsigned char *)p;
	int total = 0, i;

	for (i = 0; i < nbytes; i++)
	{
		unsigned int v = b[i];
		while (v)
		{
			total += (int)(v & 1);
			v >>= 1;
		}
	}
	return total;
}

/* ISO 10206 string comparison (space-padded right, like ISO 7185) */
int _pstr_cmp_iso(const char *a, int alen, const char *b, int blen)
{
	int n = alen > blen ? alen : blen;
	int i;

	for (i = 0; i < n; i++)
	{
		unsigned char ca = (i < alen) ? (unsigned char)a[i] : (unsigned char)' ';
		unsigned char cb = (i < blen) ? (unsigned char)b[i] : (unsigned char)' ';
		if (ca != cb)
			return (int)ca - (int)cb;
	}
	return 0;
}

/* Read boolean from text file */
int _rdb(struct file *f)
{
	int c, res = 0;

	_rf(f);
	_skipsp(f);
	c = (unsigned char)*f->ptr;
	if (c == 't' || c == 'T')
		res = 1;
	while ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))
	{
		_incpt(f);
		c = (unsigned char)*f->ptr;
	}
	return res;
}

/* Memory helpers */
void _pfillword(void *dst, int count, int val)
{
	unsigned short *p = (unsigned short *)dst;
	unsigned short v = (unsigned short)val;
	while (count-- > 0)
		*p++ = v;
}

int _pcmpbyte(const void *a, const void *b, int len)
{
	const unsigned char *pa = (const unsigned char *)a;
	const unsigned char *pb = (const unsigned char *)b;
	while (len-- > 0)
	{
		if (*pa != *pb)
			return (int)*pa - (int)*pb;
		pa++;
		pb++;
	}
	return 0;
}

/* DateUtils helpers */
int _pisvaliddate(int y, int m, int d)
{
	static const int mdays[12] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
	int maxd;

	if (y < 1 || y > 9999 || m < 1 || m > 12 || d < 1)
		return 0;
	maxd = mdays[m - 1];
	if (m == 2 && _pisleapyear(y))
		maxd = 29;
	return d <= maxd;
}

int _pweeksinyear_dt(double dt)
{
	int y = 0, m = 0, d = 0;
	_pdecdate(dt, &y, &m, &d);
	return _pweeksinyear(y);
}

/* SysUtils FormatFloat(fmt, val) */
void _pfmtfloat(const char *fmt, int flen, double val, char *dst, int cap)
{
	int dotpos = -1, i, frac_min = 0, frac_max = 0, has_comma = 0;
	char buf[260];
	int len, start = 0, n = 0;

	for (i = 0; i < flen; i++)
	{
		if (fmt[i] == '.')
			dotpos = i;
		else if (fmt[i] == ',')
			has_comma = 1;
		else if (dotpos >= 0)
		{
			if (fmt[i] == '0')
			{
				frac_min++;
				frac_max++;
			}
			else if (fmt[i] == '#')
				frac_max++;
		}
	}
	if (dotpos < 0)
		frac_max = 0;

	_pws_begin(buf, 255);
	_pws_real(val, 0, frac_max);
	_pws_end();

	len = (unsigned char)buf[0];
	while (start < len && buf[1 + start] == ' ')
		start++;

	/* Trim trailing optional fractional zeros down to frac_min */
	if (frac_max > frac_min)
	{
		int dp = -1;
		for (i = start; i < len; i++)
		{
			if (buf[1 + i] == '.')
			{
				dp = i;
				break;
			}
		}
		if (dp >= 0)
		{
			int keep = dp + 1 + frac_min;
			while (len > keep && buf[len] == '0')
				len--;
			if (frac_min == 0 && len == dp + 1)
				len = dp;
		}
	}

	if (has_comma)
	{
		/* Insert thousands separators in integer part */
		int dp = len, sign_off = start, int_len, pos;
		for (i = start; i < len; i++)
		{
			if (buf[1 + i] == '.')
			{
				dp = i;
				break;
			}
		}
		if (sign_off < dp && (buf[1 + sign_off] == '-' || buf[1 + sign_off] == '+'))
		{
			if (n < cap)
				dst[1 + n++] = buf[1 + sign_off];
			sign_off++;
		}
		int_len = dp - sign_off;
		for (i = 0; i < int_len; i++)
		{
			pos = int_len - i;
			if (i > 0 && (pos % 3) == 0 && n < cap)
				dst[1 + n++] = ',';
			if (n < cap)
				dst[1 + n++] = buf[1 + sign_off + i];
		}
		for (i = dp; i < len && n < cap; i++)
			dst[1 + n++] = buf[1 + i];
	}
	else
	{
		n = len - start;
		if (n > cap)
			n = cap;
		if (n > 0)
			w13_copy(dst + 1, buf + 1 + start, (size_t)n);
	}
	dst[0] = (char)n;
}

/* TStringList extended methods (matching struct p_tsl in w12rt.c) */
struct p_tsl_view {
	int count;
	int cap;
	unsigned char sorted;
	unsigned char strict_delim;
	unsigned char case_sens;
	unsigned char duplicates;
	unsigned char delimiter;
	char **items;
};

void _tsl_adddelim(void *p, const char *s, int slen)
{
	struct p_tsl_view *sl = (struct p_tsl_view *)p;
	int i = 0, start;
	char delim;

	if (!sl)
		return;
	delim = (char)sl->delimiter;
	while (i < slen)
	{
		if (!sl->strict_delim)
		{
			while (i < slen && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n'))
				i++;
			if (i >= slen)
				break;
		}
		start = i;
		while (i < slen && s[i] != delim && (sl->strict_delim || (s[i] != ' ' && s[i] != '\t' && s[i] != '\r' && s[i] != '\n')))
			i++;
		_tsl_add(p, s + start, i - start);
		if (i < slen && s[i] == delim)
			i++;
	}
}

void _tsl_addarr(void *p, void *da)
{
	int n, i;
	const char *base;

	if (!p || !da)
		return;
	n = _dalen(da);
	base = (const char *)da;
	for (i = 0; i < n; i++)
	{
		const unsigned char *el = (const unsigned char *)(base + (size_t)i * 256);
		_tsl_add(p, (const char *)(el + 1), (int)el[0]);
	}
}

void *_tsl_toarr(void *p)
{
	struct p_tsl_view *sl = (struct p_tsl_view *)p;
	void *da = (void *)0;
	int i;

	if (!sl || sl->count <= 0)
		return da;
	_daset(&da, sl->count, 256);
	if (!da)
		return da;
	for (i = 0; i < sl->count; i++)
		_tsl_get(p, i, ((char *)da) + (size_t)i * 256, 255);
	return da;
}

void _tsl_insert(void *p, int idx, const char *s, int slen)
{
	struct p_tsl_view *sl = (struct p_tsl_view *)p;
	char *last;
	int i;

	if (!sl)
		return;
	_tsl_add(p, s, slen);
	if (idx < 0)
		idx = 0;
	if (idx >= sl->count - 1)
		return;
	last = sl->items[sl->count - 1];
	for (i = sl->count - 1; i > idx; i--)
		sl->items[i] = sl->items[i - 1];
	sl->items[idx] = last;
}

void _tsl_exch(void *p, int i, int j)
{
	struct p_tsl_view *sl = (struct p_tsl_view *)p;
	char *tmp;

	if (!sl || i < 0 || j < 0 || i >= sl->count || j >= sl->count)
		return;
	tmp = sl->items[i];
	sl->items[i] = sl->items[j];
	sl->items[j] = tmp;
}

/* TStringList.CustomSort: cmp is a Pascal function(List: TStringList; i, j: Integer): Integer */
typedef int (*tsl_cmp_fn)(void *list, int i, int j);

void _tsl_csort(void *p, void *cmp_ptr)
{
	struct p_tsl_view *sl = (struct p_tsl_view *)p;
	tsl_cmp_fn cmp = (tsl_cmp_fn)cmp_ptr;
	int i, j;

	if (!sl || !cmp || sl->count < 2)
		return;
	/* Insertion sort: stable and works cleanly with index-based comparator */
	for (i = 1; i < sl->count; i++)
	{
		for (j = i; j > 0 && cmp(p, j - 1, j) > 0; j--)
		{
			char *tmp = sl->items[j - 1];
			sl->items[j - 1] = sl->items[j];
			sl->items[j] = tmp;
		}
	}
}

/* TList runtime (field layout matches Pascal TListRec) */
struct p_tlst {
	int count;
	int cap;
	void **items;
};

void *_tlst_create(void)
{
	struct p_tlst *l = (struct p_tlst *)malloc(sizeof(struct p_tlst));
	if (!l)
		return (void *)0;
	w13_zero((char *)l, sizeof(struct p_tlst));
	return (void *)l;
}

void _tlst_clear(void *p)
{
	struct p_tlst *l = (struct p_tlst *)p;
	if (!l)
		return;
	if (l->items)
	{
		free(l->items);
		l->items = (void **)0;
	}
	l->count = 0;
	l->cap = 0;
}

void _tlst_free(void *p)
{
	if (!p)
		return;
	_tlst_clear(p);
	free(p);
}

static int tlst_grow(struct p_tlst *l, int need)
{
	int ncap;
	void **ni;

	if (need <= l->cap)
		return 1;
	ncap = l->cap ? l->cap * 2 : 8;
	while (ncap < need)
		ncap *= 2;
	ni = (void **)malloc((size_t)ncap * sizeof(void *));
	if (!ni)
		return 0;
	if (l->items && l->count > 0)
		w13_copy((char *)ni, (const char *)l->items, (size_t)l->count * sizeof(void *));
	if (l->items)
		free(l->items);
	l->items = ni;
	l->cap = ncap;
	return 1;
}

int _tlst_add(void *p, void *item)
{
	struct p_tlst *l = (struct p_tlst *)p;
	if (!l || !tlst_grow(l, l->count + 1))
		return -1;
	l->items[l->count] = item;
	return l->count++;
}

void _tlst_insert(void *p, int idx, void *item)
{
	struct p_tlst *l = (struct p_tlst *)p;
	int i;

	if (!l || !tlst_grow(l, l->count + 1))
		return;
	if (idx < 0)
		idx = 0;
	if (idx > l->count)
		idx = l->count;
	for (i = l->count; i > idx; i--)
		l->items[i] = l->items[i - 1];
	l->items[idx] = item;
	l->count++;
}

void _tlst_delete(void *p, int idx)
{
	struct p_tlst *l = (struct p_tlst *)p;
	int i;

	if (!l || idx < 0 || idx >= l->count)
		return;
	for (i = idx; i + 1 < l->count; i++)
		l->items[i] = l->items[i + 1];
	l->count--;
}

void _tlst_exch(void *p, int i, int j)
{
	struct p_tlst *l = (struct p_tlst *)p;
	void *tmp;

	if (!l || i < 0 || j < 0 || i >= l->count || j >= l->count)
		return;
	tmp = l->items[i];
	l->items[i] = l->items[j];
	l->items[j] = tmp;
}

void *_tlst_first(void *p)
{
	struct p_tlst *l = (struct p_tlst *)p;
	if (!l || l->count <= 0)
		return (void *)0;
	return l->items[0];
}

void *_tlst_last(void *p)
{
	struct p_tlst *l = (struct p_tlst *)p;
	if (!l || l->count <= 0)
		return (void *)0;
	return l->items[l->count - 1];
}

int _tlst_indexof(void *p, void *item)
{
	struct p_tlst *l = (struct p_tlst *)p;
	int i;

	if (!l)
		return -1;
	for (i = 0; i < l->count; i++)
		if (l->items[i] == item)
			return i;
	return -1;
}

void *_tlst_get(void *p, int idx)
{
	struct p_tlst *l = (struct p_tlst *)p;
	if (!l || idx < 0 || idx >= l->count)
		return (void *)0;
	return l->items[idx];
}

void _tlst_set(void *p, int idx, void *item)
{
	struct p_tlst *l = (struct p_tlst *)p;
	if (!l || idx < 0 || idx >= l->count)
		return;
	l->items[idx] = item;
}

/* string.Split(seps, opts) -> TStringArray (dyn array of string[255]) */
static int is_sep_ch(char c, const char *seps, int nseps)
{
	int i;
	for (i = 0; i < nseps; i++)
		if (seps[i] == c)
			return 1;
	return 0;
}

void *_pstr_split(const char *s, int slen, const char *seps, int nseps, int opts)
{
	void *da = (void *)0;
	int pass, count = 0, i, start, idx;

	for (pass = 0; pass < 2; pass++)
	{
		if (pass == 1)
		{
			if (opts == 2 && count > 0)
			{
				/* ExcludeLastEmpty: drop trailing empty element if string ended with sep */
				if (slen > 0 && is_sep_ch(s[slen - 1], seps, nseps))
					count--;
			}
			if (count <= 0)
				return da;
			_daset(&da, count, 256);
			if (!da)
				return da;
		}
		idx = 0;
		start = 0;
		for (i = 0; i <= slen; i++)
		{
			if (i == slen || is_sep_ch(s[i], seps, nseps))
			{
				int toklen = i - start;
				if (opts == 1 && toklen == 0)
				{
					/* ExcludeEmpty */
				}
				else
				{
					if (pass == 0)
						count++;
					else if (idx < count)
					{
						char *el = ((char *)da) + (size_t)idx * 256;
						int n = toklen > 255 ? 255 : toklen;
						el[0] = (char)n;
						if (n > 0)
							w13_copy(el + 1, s + start, (size_t)n);
						idx++;
					}
				}
				start = i + 1;
			}
		}
	}
	return da;
}

/* string.Join(sep, arr) -> ShortString */
void _pstr_join(const char *sep, int seplen, void *da, char *dst, int cap)
{
	int n = _dalen(da), i, pos = 0;
	const char *base = (const char *)da;

	for (i = 0; i < n; i++)
	{
		const unsigned char *el = (const unsigned char *)(base + (size_t)i * 256);
		int elen = (int)el[0];
		int k;
		if (i > 0)
		{
			for (k = 0; k < seplen && pos < cap; k++)
				dst[1 + pos++] = sep[k];
		}
		for (k = 0; k < elen && pos < cap; k++)
			dst[1 + pos++] = (char)el[1 + k];
	}
	dst[0] = (char)pos;
}

/* Path utilities (SysUtils) */
static int last_path_sep(const char *s, int slen)
{
	int i;
	for (i = slen - 1; i >= 0; i--)
		if (s[i] == '/' || s[i] == '\\' || s[i] == ':')
			return i;
	return -1;
}

void _pextdir(const char *s, int slen, char *dst, int cap)
{
	int p = last_path_sep(s, slen);
	int n = (p > 0) ? p : (p == 0 ? 1 : 0);
	if (n > cap) n = cap;
	if (n > 0) w13_copy(dst + 1, s, (size_t)n);
	dst[0] = (char)n;
}

void _pextpath(const char *s, int slen, char *dst, int cap)
{
	int p = last_path_sep(s, slen);
	int n = (p >= 0) ? (p + 1) : 0;
	if (n > cap) n = cap;
	if (n > 0) w13_copy(dst + 1, s, (size_t)n);
	dst[0] = (char)n;
}

void _pextname(const char *s, int slen, char *dst, int cap)
{
	int p = last_path_sep(s, slen);
	int start = p + 1;
	int n = slen - start;
	if (n > cap) n = cap;
	if (n > 0) w13_copy(dst + 1, s + start, (size_t)n);
	dst[0] = (char)n;
}

void _pextext(const char *s, int slen, char *dst, int cap)
{
	int p = last_path_sep(s, slen);
	int i, dot = -1;
	for (i = slen - 1; i > p; i--)
	{
		if (s[i] == '.')
		{
			dot = i;
			break;
		}
	}
	if (dot < 0)
	{
		dst[0] = 0;
		return;
	}
	{
		int n = slen - dot;
		if (n > cap) n = cap;
		if (n > 0) w13_copy(dst + 1, s + dot, (size_t)n);
		dst[0] = (char)n;
	}
}

void _pchgext(const char *s, int slen, const char *ext, int elen, char *dst, int cap)
{
	int p = last_path_sep(s, slen);
	int i, base_end = slen, pos = 0;

	for (i = slen - 1; i > p; i--)
	{
		if (s[i] == '.')
		{
			base_end = i;
			break;
		}
	}
	if (base_end > cap) base_end = cap;
	if (base_end > 0)
	{
		w13_copy(dst + 1, s, (size_t)base_end);
		pos = base_end;
	}
	for (i = 0; i < elen && pos < cap; i++)
		dst[1 + pos++] = ext[i];
	dst[0] = (char)pos;
}

void _pconcatpaths(void *da, char *dst, int cap)
{
	int n = _dalen(da), i, pos = 0;
	const char *base = (const char *)da;

	for (i = 0; i < n; i++)
	{
		const unsigned char *el = (const unsigned char *)(base + (size_t)i * 256);
		int elen = (int)el[0];
		int k = 0;
		if (elen == 0)
			continue;
		if (pos > 0 && dst[pos] != '/' && dst[pos] != '\\')
		{
			if (el[1] != '/' && el[1] != '\\' && pos < cap)
				dst[1 + pos++] = '/';
		}
		else if (pos > 0 && (el[1] == '/' || el[1] == '\\'))
			k = 1;
		for (; k < elen && pos < cap; k++)
			dst[1 + pos++] = (char)el[1 + k];
	}
	dst[0] = (char)pos;
}

int _pfilegetattr(const char *s, int slen)
{
	char buf[260];
	int fd, n = slen > 255 ? 255 : slen;

	if (n <= 0)
		return -1;
	w13_copy(buf, s, (size_t)n);
	buf[n] = '\0';
	fd = open(buf, O_RDONLY);
	if (fd < 0)
		return -1;
	close(fd);
	return 0x20; /* faArchive */
}

/* Portable FindFirst/FindNext/FindClose stub (no <dirent.h> in ACK libcc.ansi) */
int _pfindfirst(const char *pat, int plen, int attr, void *rec)
{
	(void)pat; (void)plen; (void)attr; (void)rec;
	_pdoserr = 18; /* no more files */
	return 18;
}

int _pfindnext(void *rec)
{
	(void)rec;
	_pdoserr = 18;
	return 18;
}

void _pfindclose(void *rec)
{
	(void)rec;
}

/* ISO 10206 string slice assignment: dst[lo..hi] := src */
void _tstr_setslice(char *dst, int cap, int lo, int hi, const char *src, int slen)
{
	int dlen = (unsigned char)dst[0];
	int i, n;

	if (lo < 1) lo = 1;
	if (hi > cap) hi = cap;
	if (lo > hi)
		return;
	n = hi - lo + 1;
	for (i = 0; i < n; i++)
		dst[lo + i] = (i < slen) ? src[i] : ' ';
	if (hi > dlen)
		dst[0] = (char)hi;
}

/* Math array reductions: MaxValue, MinValue, SumOfSquares (real & int) */
double _pmaxval_r(const double *a, int n)
{
	double m;
	int i;
	if (!a || n <= 0) return 0.0;
	m = a[0];
	for (i = 1; i < n; i++)
		if (a[i] > m) m = a[i];
	return m;
}

double _pminval_r(const double *a, int n)
{
	double m;
	int i;
	if (!a || n <= 0) return 0.0;
	m = a[0];
	for (i = 1; i < n; i++)
		if (a[i] < m) m = a[i];
	return m;
}

double _psumsq_r(const double *a, int n)
{
	double s = 0.0;
	int i;
	if (!a || n <= 0) return 0.0;
	for (i = 0; i < n; i++)
		s += a[i] * a[i];
	return s;
}

int _pmaxval_i(const int *a, int n)
{
	int m, i;
	if (!a || n <= 0) return 0;
	m = a[0];
	for (i = 1; i < n; i++)
		if (a[i] > m) m = a[i];
	return m;
}

int _pminval_i(const int *a, int n)
{
	int m, i;
	if (!a || n <= 0) return 0;
	m = a[0];
	for (i = 1; i < n; i++)
		if (a[i] < m) m = a[i];
	return m;
}
