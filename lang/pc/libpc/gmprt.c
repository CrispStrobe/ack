/* $Id$ */
/*
 * Built-in "gmp" unit for em_pc: the mpz_* subset of GNU MP that Free
 * Pascal programs use, with the FPC unit's names and argument order.
 *
 * An mpz_t has GMP's layout (alloc, size, d): size is the number of limbs
 * with the sign of the number.  Limbs here are base 10000 in unsigned
 * shorts, so every product of two limbs fits in an unsigned long on all
 * targets, and decimal conversion is cheap.  An mpz_t that was never
 * initialized (all zero) reads as 0.
 *
 * em_pc pushes the arguments of an extern routine like a C compiler, so
 * these functions take their arguments in the Pascal order.  "longint"
 * is a C long.
 */

#include <stdlib.h>
#include <em_abs.h>
#include "pc.h"

#define B 10000L
#define BDIG 4

typedef unsigned short limb;

typedef struct
{
	long alloc;
	long size;
	limb* d;
} mpz;

extern struct file** _extfl;
extern int _extflc;

static void* g_alloc(long n)
{
	void* p = malloc((unsigned)(n > 0 ? n : 1));
	if (!p)
		_trp(EHEAP);
	return p;
}

static long zlen(mpz* z)
{
	return z->size < 0 ? -z->size : z->size;
}

static void zfit(mpz* z, long n)
{
	limb* nd;
	long i, len;

	if (z->d && z->alloc >= n)
		return;
	if (n < 4)
		n = 4;
	nd = (limb*)g_alloc(n * (long)sizeof(limb));
	len = z->d ? zlen(z) : 0;
	for (i = 0; i < len; i++)
		nd[i] = z->d[i];
	if (z->d)
		free(z->d);
	z->d = nd;
	z->alloc = n;
}

static void znorm(mpz* z, long len, int neg)
{
	while (len > 0 && z->d[len - 1] == 0)
		len--;
	z->size = neg && len ? -len : len;
}

/* |a| vs |b| */
static int ucmp(mpz* a, mpz* b)
{
	long la = zlen(a), lb = zlen(b), i;
	if (la != lb)
		return la < lb ? -1 : 1;
	for (i = la - 1; i >= 0; i--)
		if (a->d[i] != b->d[i])
			return a->d[i] < b->d[i] ? -1 : 1;
	return 0;
}

/* r = value of z, with its own storage */
static void zcopy(mpz* r, mpz* z)
{
	long i, n = zlen(z);
	if (r == z)
		return;
	zfit(r, n);
	for (i = 0; i < n; i++)
		r->d[i] = z->d[i];
	r->size = z->size;
}

static void zfree(mpz* z)
{
	if (z->d)
		free(z->d);
	z->d = 0;
	z->alloc = z->size = 0;
}

static void zset_ul(mpz* z, unsigned long u, int neg)
{
	long n = 0;
	zfit(z, 4);
	while (u)
	{
		z->d[n++] = (limb)(u % B);
		u /= B;
	}
	znorm(z, n, neg);
}

/* r = |a| + |b| (sign neg) */
static void uadd(mpz* r, mpz* a, mpz* b, int neg)
{
	long la = zlen(a), lb = zlen(b), n = la > lb ? la : lb, i;
	long carry = 0;
	mpz t;
	t.d = 0;
	t.alloc = 0;
	zfit(&t, n + 1);
	for (i = 0; i < n; i++)
	{
		long s = carry + (i < la ? a->d[i] : 0) + (i < lb ? b->d[i] : 0);
		t.d[i] = (limb)(s % B);
		carry = s / B;
	}
	t.d[n] = (limb)carry;
	znorm(&t, n + 1, neg);
	zfree(r);
	*r = t;
}

/* r = |a| - |b|, |a| >= |b| (sign neg) */
static void usub(mpz* r, mpz* a, mpz* b, int neg)
{
	long la = zlen(a), lb = zlen(b), i;
	long borrow = 0;
	mpz t;
	t.d = 0;
	t.alloc = 0;
	zfit(&t, la);
	for (i = 0; i < la; i++)
	{
		long s = (long)a->d[i] - borrow - (i < lb ? b->d[i] : 0);
		borrow = 0;
		if (s < 0)
		{
			s += B;
			borrow = 1;
		}
		t.d[i] = (limb)s;
	}
	znorm(&t, la, neg);
	zfree(r);
	*r = t;
}

static void zaddsub(mpz* r, mpz* a, mpz* b, int bneg)
{
	int an = a->size < 0, bn = (b->size < 0) ^ bneg;
	if (an == bn)
		uadd(r, a, b, an);
	else if (ucmp(a, b) >= 0)
		usub(r, a, b, an);
	else
		usub(r, b, a, bn);
}

static void zmul(mpz* r, mpz* a, mpz* b)
{
	long la = zlen(a), lb = zlen(b), i, j;
	mpz t;
	t.d = 0;
	t.alloc = 0;
	zfit(&t, la + lb + 1);
	for (i = 0; i < la + lb + 1; i++)
		t.d[i] = 0;
	for (i = 0; i < la; i++)
	{
		unsigned long carry = 0, ai = a->d[i];
		if (!ai)
			continue;
		for (j = 0; j < lb; j++)
		{
			unsigned long s = ai * b->d[j] + t.d[i + j] + carry;
			t.d[i + j] = (limb)(s % B);
			carry = s / B;
		}
		for (j = i + lb; carry; j++)
		{
			unsigned long s = t.d[j] + carry;
			t.d[j] = (limb)(s % B);
			carry = s / B;
		}
	}
	znorm(&t, la + lb + 1, (a->size < 0) != (b->size < 0));
	zfree(r);
	*r = t;
}

/* z = z * m + c in place, m < 400000 */
static void zmul_small(mpz* z, unsigned long m, unsigned long c)
{
	long n = zlen(z), i;
	int neg = z->size < 0;
	unsigned long carry = c;
	zfit(z, n + 3);
	for (i = 0; i < n; i++)
	{
		unsigned long s = z->d[i] * m + carry;
		z->d[i] = (limb)(s % B);
		carry = s / B;
	}
	while (carry)
	{
		z->d[n++] = (limb)(carry % B);
		carry /= B;
	}
	znorm(z, n, neg);
}

/* |z| /= d in place (d < 400000), returns |z| mod d */
static unsigned long zdiv_small(mpz* z, unsigned long d)
{
	long i, n = zlen(z);
	unsigned long rem = 0;
	for (i = n - 1; i >= 0; i--)
	{
		unsigned long cur = rem * B + z->d[i];
		z->d[i] = (limb)(cur / d);
		rem = cur % d;
	}
	znorm(z, n, z->size < 0);
	return rem;
}

/* q = |a| / |b|, r = |a| mod |b| (both non-negative), b != 0 */
static void udivmod(mpz* q, mpz* r, mpz* a, mpz* b)
{
	long la = zlen(a), i;
	mpz qq, rr, t;
	qq.d = rr.d = t.d = 0;
	qq.alloc = rr.alloc = t.alloc = 0;
	zfit(&qq, la + 1);
	zfit(&rr, zlen(b) + 2);
	rr.size = 0;
	for (i = la - 1; i >= 0; i--)
	{
		int lo = 0, hi = (int)B - 1;
		zmul_small(&rr, (unsigned long)B, a->d[i]);
		/* largest digit with |b| * digit <= rr */
		while (lo < hi)
		{
			int mid = (lo + hi + 1) / 2;
			zcopy(&t, b);
			if (t.size < 0)
				t.size = -t.size;
			zmul_small(&t, (unsigned long)mid, 0);
			if (ucmp(&t, &rr) <= 0)
				lo = mid;
			else
				hi = mid - 1;
		}
		qq.d[i] = (limb)lo;
		if (lo)
		{
			zcopy(&t, b);
			if (t.size < 0)
				t.size = -t.size;
			zmul_small(&t, (unsigned long)lo, 0);
			usub(&rr, &rr, &t, 0);
		}
	}
	znorm(&qq, la, 0);
	zfree(&t);
	if (q)
	{
		zfree(q);
		*q = qq;
	}
	else
		zfree(&qq);
	if (r)
	{
		zfree(r);
		*r = rr;
	}
	else
		zfree(&rr);
}

/* mode: 't' truncate, 'f' floor, 'c' ceiling */
static void zdivmod(mpz* q, mpz* r, mpz* n, mpz* d, int mode)
{
	int nneg = n->size < 0, dneg = d->size < 0;
	mpz qq, rr, dd;
	qq.d = rr.d = dd.d = 0;
	qq.alloc = rr.alloc = dd.alloc = 0;
	if (!d->size)
		_trp(EIDIVZ);
	zcopy(&dd, d); /* d may be q or r */
	udivmod(&qq, &rr, n, &dd);
	if (qq.size && nneg != dneg)
		qq.size = -qq.size;
	if (rr.size && nneg)
		rr.size = -rr.size;
	if (rr.size && mode != 't' && ((mode == 'f') == (nneg != dneg)))
	{
		/* adjust: q -= 1 (floor) or q += 1 (ceiling), r += d or r -= d */
		mpz one;
		one.d = 0;
		one.alloc = 0;
		zset_ul(&one, 1, 0);
		zaddsub(&qq, &qq, &one, mode == 'f');
		zaddsub(&rr, &rr, &dd, mode != 'f');
		zfree(&one);
	}
	zfree(&dd);
	if (q)
	{
		zfree(q);
		*q = qq;
	}
	else
		zfree(&qq);
	if (r)
	{
		zfree(r);
		*r = rr;
	}
	else
		zfree(&rr);
}

static void ztmp_ul(mpz* t, unsigned long u)
{
	t->d = 0;
	t->alloc = 0;
	zset_ul(t, u, 0);
}

static void ztmp_sl(mpz* t, long s)
{
	t->d = 0;
	t->alloc = 0;
	zset_ul(t, s < 0 ? (unsigned long)-s : (unsigned long)s, s < 0);
}

/* Number of digits of |z| in base 10 (z != 0) */
static long zdigits10(mpz* z)
{
	long n = zlen(z), k = (n - 1) * BDIG;
	limb top = z->d[n - 1];
	while (top)
	{
		k++;
		top /= 10;
	}
	return k;
}

/* ---- initialization and assignment ---- */

void _uinit_gmp(void) {}
void _ufini_gmp(void) {}

void mpz_init(mpz* z)
{
	z->d = 0;
	z->alloc = 0;
	zfit(z, 4);
	z->size = 0;
}

void mpz_init2(mpz* z, long bits)
{
	mpz_init(z);
}

void mpz_clear(mpz* z) { zfree(z); }
void mpz_set(mpz* r, mpz* a) { zcopy(r, a); }
void mpz_set_ui(mpz* r, unsigned long u) { zset_ul(r, u, 0); }
void mpz_set_si(mpz* r, long s)
{
	zset_ul(r, s < 0 ? (unsigned long)-s : (unsigned long)s, s < 0);
}
void mpz_init_set(mpz* r, mpz* a)
{
	mpz_init(r);
	zcopy(r, a);
}
void mpz_init_set_ui(mpz* r, unsigned long u)
{
	mpz_init(r);
	mpz_set_ui(r, u);
}
void mpz_init_set_si(mpz* r, long s)
{
	mpz_init(r);
	mpz_set_si(r, s);
}
void mpz_swap(mpz* a, mpz* b)
{
	mpz t = *a;
	*a = *b;
	*b = t;
}

static int digval(int c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'a' && c <= 'z')
		return c - 'a' + 10;
	if (c >= 'A' && c <= 'Z')
		return c - 'A' + 10;
	return 99;
}

long mpz_set_str(mpz* r, char* s, long base)
{
	int neg = 0, any = 0;
	if (!s)
		return -1;
	while (*s == ' ' || *s == '\t' || *s == '\n')
		s++;
	if (*s == '-')
	{
		neg = 1;
		s++;
	}
	if (base == 0)
	{
		base = 10;
		if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X'))
		{
			base = 16;
			s += 2;
		}
		else if (s[0] == '0' && (s[1] == 'b' || s[1] == 'B'))
		{
			base = 2;
			s += 2;
		}
		else if (s[0] == '0' && s[1])
			base = 8;
	}
	if (base < 2 || base > 36)
		return -1;
	zset_ul(r, 0, 0);
	for (; *s; s++)
	{
		int v;
		if (*s == ' ' || *s == '\t' || *s == '\n')
			continue;
		v = digval(*s);
		if (v >= base)
			return -1;
		zmul_small(r, (unsigned long)base, (unsigned long)v);
		any = 1;
	}
	if (!any)
		return -1;
	if (neg && r->size)
		r->size = -r->size;
	return 0;
}

long mpz_init_set_str(mpz* r, char* s, long base)
{
	mpz_init(r);
	return mpz_set_str(r, s, base);
}

unsigned long mpz_get_ui(mpz* a)
{
	unsigned long v = 0;
	long i;
	for (i = zlen(a) - 1; i >= 0; i--)
		v = v * B + a->d[i];
	return v;
}

long mpz_get_si(mpz* a)
{
	long v = (long)mpz_get_ui(a);
	return a->size < 0 ? -v : v;
}

double mpz_get_d(mpz* a)
{
	double v = 0;
	long i;
	for (i = zlen(a) - 1; i >= 0; i--)
		v = v * B + a->d[i];
	return a->size < 0 ? -v : v;
}

void mpz_set_d(mpz* r, double v)
{
	int neg = v < 0;
	long n = 0;
	double p = 1;
	if (neg)
		v = -v;
	while (p * B <= v)
		p *= B;
	zfit(r, 4);
	r->size = 0;
	for (; p >= 1; p /= B)
	{
		long dgt = (long)(v / p);
		v -= dgt * p;
		zmul_small(r, (unsigned long)B, (unsigned long)dgt);
	}
	if (neg && r->size)
		r->size = -r->size;
	(void)n;
}

long mpz_sizeinbase(mpz* a, long base)
{
	long n;
	mpz t;
	if (!a->size)
		return 1;
	if (base == 10)
		return zdigits10(a);
	t.d = 0;
	t.alloc = 0;
	zcopy(&t, a);
	for (n = 0; t.size; n++)
		zdiv_small(&t, (unsigned long)base);
	zfree(&t);
	return n;
}

char* mpz_get_str(char* s, long base, mpz* a)
{
	long n, i, k;
	int neg = a->size < 0;
	static const char digs[] = "0123456789abcdefghijklmnopqrstuvwxyz";
	if (base < 0)
		base = -base;
	if (base < 2 || base > 36)
		base = 10;
	n = mpz_sizeinbase(a, base);
	if (!s)
		s = (char*)g_alloc(n + 2);
	k = 0;
	if (neg)
		s[k++] = '-';
	if (!a->size)
		s[k++] = '0';
	else if (base == 10)
	{
		long len = zlen(a), first = 1;
		for (i = len - 1; i >= 0; i--)
		{
			char buf[BDIG];
			int j, v = a->d[i];
			for (j = BDIG - 1; j >= 0; j--)
			{
				buf[j] = (char)('0' + v % 10);
				v /= 10;
			}
			j = 0;
			if (first)
				while (j < BDIG - 1 && buf[j] == '0')
					j++;
			first = 0;
			for (; j < BDIG; j++)
				s[k++] = buf[j];
		}
	}
	else
	{
		mpz t;
		t.d = 0;
		t.alloc = 0;
		zcopy(&t, a);
		for (i = n - 1; i >= 0; i--)
			s[k + i] = digs[zdiv_small(&t, (unsigned long)base)];
		k += n;
		zfree(&t);
	}
	s[k] = '\0';
	return s;
}

/* ---- arithmetic ---- */

void mpz_add(mpz* r, mpz* a, mpz* b) { zaddsub(r, a, b, 0); }
void mpz_sub(mpz* r, mpz* a, mpz* b) { zaddsub(r, a, b, 1); }
void mpz_mul(mpz* r, mpz* a, mpz* b) { zmul(r, a, b); }

void mpz_add_ui(mpz* r, mpz* a, unsigned long u)
{
	mpz t;
	ztmp_ul(&t, u);
	zaddsub(r, a, &t, 0);
	zfree(&t);
}

void mpz_sub_ui(mpz* r, mpz* a, unsigned long u)
{
	mpz t;
	ztmp_ul(&t, u);
	zaddsub(r, a, &t, 1);
	zfree(&t);
}

void mpz_ui_sub(mpz* r, unsigned long u, mpz* a)
{
	mpz t;
	ztmp_ul(&t, u);
	zaddsub(r, &t, a, 1);
	zfree(&t);
}

void mpz_mul_ui(mpz* r, mpz* a, unsigned long u)
{
	mpz t;
	ztmp_ul(&t, u);
	zmul(r, a, &t);
	zfree(&t);
}

void mpz_mul_si(mpz* r, mpz* a, long s)
{
	mpz t;
	ztmp_sl(&t, s);
	zmul(r, a, &t);
	zfree(&t);
}

void mpz_addmul(mpz* r, mpz* a, mpz* b)
{
	mpz t;
	t.d = 0;
	t.alloc = 0;
	zmul(&t, a, b);
	zaddsub(r, r, &t, 0);
	zfree(&t);
}

void mpz_addmul_ui(mpz* r, mpz* a, unsigned long u)
{
	mpz t;
	ztmp_ul(&t, u);
	zmul(&t, a, &t);
	zaddsub(r, r, &t, 0);
	zfree(&t);
}

void mpz_submul(mpz* r, mpz* a, mpz* b)
{
	mpz t;
	t.d = 0;
	t.alloc = 0;
	zmul(&t, a, b);
	zaddsub(r, r, &t, 1);
	zfree(&t);
}

void mpz_neg(mpz* r, mpz* a)
{
	zcopy(r, a);
	r->size = -r->size;
}

void mpz_abs(mpz* r, mpz* a)
{
	zcopy(r, a);
	if (r->size < 0)
		r->size = -r->size;
}

void mpz_mul_2exp(mpz* r, mpz* a, unsigned long n)
{
	zcopy(r, a);
	while (n >= 13)
	{
		zmul_small(r, 8192, 0);
		n -= 13;
	}
	if (n)
		zmul_small(r, 1UL << n, 0);
}

static void zdiv_2exp(mpz* r, mpz* a, unsigned long n, int mode)
{
	mpz d;
	ztmp_ul(&d, 1);
	mpz_mul_2exp(&d, &d, n);
	zdivmod(r, 0, a, &d, mode);
	zfree(&d);
}

void mpz_fdiv_q_2exp(mpz* r, mpz* a, unsigned long n) { zdiv_2exp(r, a, n, 'f'); }
void mpz_tdiv_q_2exp(mpz* r, mpz* a, unsigned long n) { zdiv_2exp(r, a, n, 't'); }
void mpz_cdiv_q_2exp(mpz* r, mpz* a, unsigned long n) { zdiv_2exp(r, a, n, 'c'); }

void mpz_tdiv_q(mpz* q, mpz* n, mpz* d) { zdivmod(q, 0, n, d, 't'); }
void mpz_tdiv_r(mpz* r, mpz* n, mpz* d) { zdivmod(0, r, n, d, 't'); }
void mpz_tdiv_qr(mpz* q, mpz* r, mpz* n, mpz* d) { zdivmod(q, r, n, d, 't'); }
void mpz_fdiv_q(mpz* q, mpz* n, mpz* d) { zdivmod(q, 0, n, d, 'f'); }
void mpz_fdiv_r(mpz* r, mpz* n, mpz* d) { zdivmod(0, r, n, d, 'f'); }
void mpz_fdiv_qr(mpz* q, mpz* r, mpz* n, mpz* d) { zdivmod(q, r, n, d, 'f'); }
void mpz_cdiv_q(mpz* q, mpz* n, mpz* d) { zdivmod(q, 0, n, d, 'c'); }
void mpz_cdiv_r(mpz* r, mpz* n, mpz* d) { zdivmod(0, r, n, d, 'c'); }
void mpz_divexact(mpz* q, mpz* n, mpz* d) { zdivmod(q, 0, n, d, 't'); }

void mpz_mod(mpz* r, mpz* n, mpz* d)
{
	mpz dd;
	dd.d = 0;
	dd.alloc = 0;
	zcopy(&dd, d);
	if (dd.size < 0)
		dd.size = -dd.size;
	zdivmod(0, r, n, &dd, 'f');
	zfree(&dd);
}

static unsigned long zdiv_ui(mpz* q, mpz* r, mpz* n, unsigned long d, int mode)
{
	mpz t, rr;
	unsigned long res;
	ztmp_ul(&t, d);
	rr.d = 0;
	rr.alloc = 0;
	zdivmod(q, &rr, n, &t, mode);
	res = mpz_get_ui(&rr);
	if (r)
		zcopy(r, &rr);
	zfree(&rr);
	zfree(&t);
	return res;
}

unsigned long mpz_tdiv_q_ui(mpz* q, mpz* n, unsigned long d) { return zdiv_ui(q, 0, n, d, 't'); }
unsigned long mpz_tdiv_r_ui(mpz* r, mpz* n, unsigned long d) { return zdiv_ui(0, r, n, d, 't'); }
unsigned long mpz_tdiv_qr_ui(mpz* q, mpz* r, mpz* n, unsigned long d) { return zdiv_ui(q, r, n, d, 't'); }
unsigned long mpz_tdiv_ui(mpz* n, unsigned long d) { return zdiv_ui(0, 0, n, d, 't'); }
unsigned long mpz_fdiv_q_ui(mpz* q, mpz* n, unsigned long d) { return zdiv_ui(q, 0, n, d, 'f'); }
unsigned long mpz_fdiv_r_ui(mpz* r, mpz* n, unsigned long d) { return zdiv_ui(0, r, n, d, 'f'); }
unsigned long mpz_fdiv_qr_ui(mpz* q, mpz* r, mpz* n, unsigned long d) { return zdiv_ui(q, r, n, d, 'f'); }
unsigned long mpz_fdiv_ui(mpz* n, unsigned long d) { return zdiv_ui(0, 0, n, d, 'f'); }
unsigned long mpz_cdiv_q_ui(mpz* q, mpz* n, unsigned long d) { return zdiv_ui(q, 0, n, d, 'c'); }
unsigned long mpz_mod_ui(mpz* r, mpz* n, unsigned long d) { return zdiv_ui(0, r, n, d, 'f'); }
void mpz_divexact_ui(mpz* q, mpz* n, unsigned long d) { (void)zdiv_ui(q, 0, n, d, 't'); }

long mpz_divisible_ui_p(mpz* n, unsigned long d)
{
	return d ? zdiv_ui(0, 0, n, d, 't') == 0 : n->size == 0;
}

long mpz_divisible_p(mpz* n, mpz* d)
{
	mpz r;
	long res;
	if (!d->size)
		return n->size == 0;
	r.d = 0;
	r.alloc = 0;
	zdivmod(0, &r, n, d, 't');
	res = r.size == 0;
	zfree(&r);
	return res;
}

void mpz_pow_ui(mpz* r, mpz* b, unsigned long e)
{
	mpz base, acc;
	base.d = acc.d = 0;
	base.alloc = acc.alloc = 0;
	zcopy(&base, b);
	zset_ul(&acc, 1, 0);
	while (e)
	{
		if (e & 1)
			zmul(&acc, &acc, &base);
		e >>= 1;
		if (e)
			zmul(&base, &base, &base);
	}
	zfree(&base);
	zfree(r);
	*r = acc;
}

void mpz_ui_pow_ui(mpz* r, unsigned long b, unsigned long e)
{
	mpz t;
	ztmp_ul(&t, b);
	mpz_pow_ui(r, &t, e);
	zfree(&t);
}

void mpz_powm(mpz* r, mpz* b, mpz* e, mpz* m)
{
	mpz base, acc, ee, mm;
	base.d = acc.d = ee.d = mm.d = 0;
	base.alloc = acc.alloc = ee.alloc = mm.alloc = 0;
	zcopy(&mm, m);
	if (mm.size < 0)
		mm.size = -mm.size;
	zcopy(&ee, e);
	mpz_mod(&base, b, &mm);
	zset_ul(&acc, 1, 0);
	while (ee.size)
	{
		if (zdiv_small(&ee, 2))
		{
			zmul(&acc, &acc, &base);
			mpz_mod(&acc, &acc, &mm);
		}
		if (ee.size)
		{
			zmul(&base, &base, &base);
			mpz_mod(&base, &base, &mm);
		}
	}
	mpz_mod(&acc, &acc, &mm);
	zfree(&base);
	zfree(&ee);
	zfree(&mm);
	zfree(r);
	*r = acc;
}

void mpz_powm_ui(mpz* r, mpz* b, unsigned long e, mpz* m)
{
	mpz t;
	ztmp_ul(&t, e);
	mpz_powm(r, b, &t, m);
	zfree(&t);
}

void mpz_sqrt(mpz* r, mpz* a)
{
	mpz x, y;
	long n;
	if (a->size <= 0)
	{
		zset_ul(r, 0, 0);
		return;
	}
	/* start above the root: 10^(ceil(digits/2)) */
	x.d = y.d = 0;
	x.alloc = y.alloc = 0;
	zset_ul(&x, 1, 0);
	for (n = (zdigits10(a) + 1) / 2; n > 0; n--)
		zmul_small(&x, 10, 0);
	for (;;)
	{
		/* y = (x + a / x) / 2 */
		zdivmod(&y, 0, a, &x, 't');
		zaddsub(&y, &y, &x, 0);
		zdiv_small(&y, 2);
		if (ucmp(&y, &x) >= 0)
			break;
		zcopy(&x, &y);
	}
	zfree(&y);
	zfree(r);
	*r = x;
}

long mpz_perfect_square_p(mpz* a)
{
	mpz s;
	long res;
	if (a->size < 0)
		return 0;
	s.d = 0;
	s.alloc = 0;
	mpz_sqrt(&s, a);
	zmul(&s, &s, &s);
	res = ucmp(&s, a) == 0;
	zfree(&s);
	return res;
}

void mpz_gcd(mpz* r, mpz* a, mpz* b)
{
	mpz x, y, t;
	x.d = y.d = t.d = 0;
	x.alloc = y.alloc = t.alloc = 0;
	zcopy(&x, a);
	zcopy(&y, b);
	if (x.size < 0)
		x.size = -x.size;
	if (y.size < 0)
		y.size = -y.size;
	while (y.size)
	{
		zdivmod(0, &t, &x, &y, 't');
		zcopy(&x, &y);
		zcopy(&y, &t);
	}
	zfree(&y);
	zfree(&t);
	zfree(r);
	*r = x;
}

unsigned long mpz_gcd_ui(mpz* r, mpz* a, unsigned long u)
{
	mpz t, g;
	unsigned long res;
	ztmp_ul(&t, u);
	g.d = 0;
	g.alloc = 0;
	mpz_gcd(&g, a, &t);
	res = mpz_get_ui(&g);
	if (r)
		zcopy(r, &g);
	zfree(&g);
	zfree(&t);
	return res;
}

void mpz_lcm(mpz* r, mpz* a, mpz* b)
{
	mpz g, p;
	g.d = p.d = 0;
	g.alloc = p.alloc = 0;
	if (!a->size || !b->size)
	{
		zset_ul(r, 0, 0);
		return;
	}
	mpz_gcd(&g, a, b);
	zmul(&p, a, b);
	if (p.size < 0)
		p.size = -p.size;
	zdivmod(r, 0, &p, &g, 't');
	zfree(&g);
	zfree(&p);
}

void mpz_fac_ui(mpz* r, unsigned long n)
{
	unsigned long i;
	zset_ul(r, 1, 0);
	for (i = 2; i <= n; i++)
		mpz_mul_ui(r, r, i);
}

/* ---- comparison ---- */

long mpz_cmp(mpz* a, mpz* b)
{
	int an = a->size < 0, bn = b->size < 0, c;
	if (an != bn)
		return an ? -1 : 1;
	c = ucmp(a, b);
	return an ? -c : c;
}

long mpz_cmp_ui(mpz* a, unsigned long u)
{
	mpz t;
	long c;
	ztmp_ul(&t, u);
	c = mpz_cmp(a, &t);
	zfree(&t);
	return c;
}

long mpz_cmp_si(mpz* a, long s)
{
	mpz t;
	long c;
	ztmp_sl(&t, s);
	c = mpz_cmp(a, &t);
	zfree(&t);
	return c;
}

long mpz_cmpabs(mpz* a, mpz* b) { return ucmp(a, b); }
long mpz_sgn(mpz* a) { return a->size < 0 ? -1 : a->size > 0; }
long mpz_odd_p(mpz* a) { return a->size ? a->d[0] & 1 : 0; }
long mpz_even_p(mpz* a) { return !mpz_odd_p(a); }

long mpz_fits_ulong_p(mpz* a)
{
	mpz t;
	long c;
	if (a->size < 0)
		return 0;
	ztmp_ul(&t, ~0UL);
	c = ucmp(a, &t) <= 0;
	zfree(&t);
	return c;
}

long mpz_fits_slong_p(mpz* a)
{
	mpz t;
	long c;
	ztmp_ul(&t, (~0UL) >> 1);
	c = ucmp(a, &t) <= 0;
	zfree(&t);
	return c;
}

/* ---- primes ---- */

static int mr_witness(mpz* n, mpz* nm1, mpz* d, long s, unsigned long a)
{
	mpz x, ta;
	long i;
	int res = 0;
	x.d = 0;
	x.alloc = 0;
	ztmp_ul(&ta, a);
	mpz_powm(&x, &ta, d, n);
	if (mpz_cmp_ui(&x, 1) == 0 || mpz_cmp(&x, nm1) == 0)
		goto done;
	for (i = 1; i < s; i++)
	{
		zmul(&x, &x, &x);
		mpz_mod(&x, &x, n);
		if (mpz_cmp(&x, nm1) == 0)
			goto done;
	}
	res = 1; /* composite */
done:
	zfree(&x);
	zfree(&ta);
	return res;
}

/* 2: certainly prime, 1: probably prime, 0: composite */
long mpz_probab_prime_p(mpz* n, long reps)
{
	static const unsigned short small[] = { 2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37 };
	mpz nm1, d;
	unsigned long p;
	long s, i;
	int comp = 0;

	if (n->size <= 0 || mpz_cmp_ui(n, 2) < 0)
		return 0;
	for (p = 2; p < 1000; p += (p == 2 ? 1 : 2))
	{
		if (mpz_cmp_ui(n, p) == 0)
			return 2;
		if (mpz_divisible_ui_p(n, p))
			return 0;
	}
	if (mpz_cmp_ui(n, 1000000UL) < 0)
		return 2; /* no factor below 1000 */
	nm1.d = d.d = 0;
	nm1.alloc = d.alloc = 0;
	mpz_sub_ui(&nm1, n, 1);
	zcopy(&d, &nm1);
	for (s = 0; !mpz_odd_p(&d); s++)
		zdiv_small(&d, 2);
	for (i = 0; i < (long)(sizeof(small) / sizeof(small[0])) && !comp; i++)
		comp = mr_witness(n, &nm1, &d, s, small[i]);
	zfree(&nm1);
	zfree(&d);
	if (comp)
		return 0;
	/* the twelve bases above decide every n below 3.3e24 */
	return zdigits10(n) <= 24 ? 2 : 1;
}

void mpz_nextprime(mpz* r, mpz* a)
{
	if (mpz_cmp_ui(a, 2) < 0)
	{
		zset_ul(r, 2, 0);
		return;
	}
	mpz_add_ui(r, a, 1);
	if (!mpz_odd_p(r) && mpz_cmp_ui(r, 2) != 0)
		mpz_add_ui(r, r, 1);
	while (!mpz_probab_prime_p(r, 25))
		mpz_add_ui(r, r, 2);
}

/* ---- output ---- */

static void out_text(char* s, int len)
{
	if (_extflc > 1 && _extfl[1] && len > 0)
		_wstrin(len, len, s, _extfl[1]);
}

/* FPC's varargs mp_printf with one argument: %Zd/%Zi/%Zu/%Zx/%ZX/%Zo
 * (mpz_t, by address), %s (PChar), %% and plain text.
 */
long mp_printf(char* fmt, void* arg)
{
	char* p = fmt;
	long n = 0;
	if (!fmt)
		return 0;
	while (*p)
	{
		char* q = p;
		while (*q && *q != '%')
			q++;
		out_text(p, (int)(q - p));
		n += q - p;
		if (!*q)
			break;
		p = q + 1;
		while (*p == '-' || *p == '+' || *p == ' ' || *p == '#' || *p == '.'
		    || (*p >= '0' && *p <= '9'))
			p++;
		if (*p == '%')
		{
			out_text("%", 1);
			n++;
			p++;
		}
		else if (*p == 'Z' && p[1])
		{
			int base = 10, up = 0;
			char* s;
			int len = 0;
			switch (p[1])
			{
				case 'x': base = 16; break;
				case 'X': base = 16; up = 1; break;
				case 'o': base = 8; break;
			}
			s = mpz_get_str(0, base, (mpz*)arg);
			while (s[len])
			{
				if (up && s[len] >= 'a' && s[len] <= 'z')
					s[len] -= 'a' - 'A';
				len++;
			}
			out_text(s, len);
			n += len;
			free(s);
			p += 2;
		}
		else if (*p == 's')
		{
			char* s = (char*)arg;
			int len = 0;
			while (s && s[len])
				len++;
			out_text(s, len);
			n += len;
			p++;
		}
		else if (*p)
			p++;
	}
	return n;
}

long mpz_out_str(void* stream, long base, mpz* a)
{
	char* s = mpz_get_str(0, base, a);
	int len = 0;
	while (s[len])
		len++;
	out_text(s, len);
	free(s);
	return len;
}
