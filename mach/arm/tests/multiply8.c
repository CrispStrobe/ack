/* Products of eight bytes: of two words that were extended, of a constant,
 * and of two operands of eight bytes. The table has patterns for each. */
#include <stdio.h>

typedef long long s8;
typedef unsigned long long u8;

static const unsigned words[] = {
	0, 1, 2, 10, 0x7fff, 0x8000, 0xffff, 0x10000, 0x12345678,
	0x7fffffff, 0x80000000u, 0x80000001u, 0xfffffff0u, 0xffffffffu
};
#define WORDS (int)(sizeof words / sizeof words[0])

static u8 sum;
volatile int vi = -7;
volatile unsigned vu = 0xfffffff9u;

static void add(u8 x)
{
	sum = (sum << 7 | sum >> 57) ^ x;
}

static void show(const char *name)
{
	printf("%s %08x%08x\n", name, (unsigned)(sum >> 32), (unsigned)sum);
	sum = 0;
}

static s8 both_signed(int a, int b) { return (s8)a * b; }
static u8 both_unsigned(unsigned a, unsigned b) { return (u8)a * b; }
static s8 mixed(int a, unsigned b) { return (s8)a * (s8)(u8)b; }
static s8 mixed2(unsigned a, int b) { return (s8)(u8)a * (s8)b; }
static s8 half1(s8 a, int b) { return a * b; }
static s8 half2(int a, s8 b) { return a * b; }
static u8 half3(u8 a, unsigned b) { return a * b; }
static s8 full(s8 a, s8 b) { return a * b; }
static s8 square(s8 a) { return a * a; }
static s8 square4(int a) { return (s8)a * a; }
static s8 add_product(s8 s, int a, int b) { return s + (s8)a * b; }
static s8 sub_product(s8 s, int a, int b) { return s - (s8)a * b; }
static unsigned high(unsigned a, unsigned b) { return (unsigned)((u8)a * b >> 32); }
static int high2(int a, int b) { return (int)((s8)a * b >> 32); }
static s8 deep(int a, int b, int c, int d)
{
	return ((s8)a * b + (s8)c * d) * ((s8)a * c - (s8)b * d) + (s8)(a ^ b) * (c + d);
}

static void constants(int a, unsigned b, s8 c)
{
	add((s8)a * 10); add((u8)b * 10); add(c * 10);
	add((s8)a * 0x7fffffffLL); add((u8)b * 0x7fffffffLL); add(c * 0x7fffffffLL);
	add((s8)a * 0x80000000LL); add((u8)b * 0x80000000LL); add(c * 0x80000000LL);
	add((s8)a * 0xffffffffLL); add((u8)b * 0xffffffffLL); add(c * 0xffffffffLL);
	add((s8)a * -3); add((u8)b * -3); add(c * -3);
	add((s8)a * 0x500000005LL); add((u8)b * 0x500000005LL); add(c * 0x500000005LL);
	add((s8)a * 0x700000000LL); add((u8)b * 0x700000000LL); add(c * 0x700000000LL);
}

/* The extended operand is used again, or changed on the way. */
static void again(int a, int b)
{
	register int i;
	register s8 total = 0;
	s8 x = a, y = b;

	add(x * y); add(x + y); add(x * y + x); add((x + 1) * y); add((x & 0xff) * y);
	add((x << 3) * (s8)b); add(-x * y); add((s8)-a * b); add(~x * y);
	for (i = 0; i < 5; i++)
		total += (s8)a++ * (b -= i) * (i + 1);
	add(total);
	add((s8)vi * vi); add((u8)vu * vu); add((s8)vi * (s8)vu);
	add((s8)a * b == (s8)b * a); add((s8)a * b < (s8)a * 3);
	add((s8)(short)a * (char)b); add((u8)(unsigned short)a * (unsigned char)b);
}

/* The product goes to a sum: SMLAL and UMLAL */
static s8 dot(int *a, int *b, int n)
{
	s8 s = 0;
	int i;

	for (i = 0; i < n; i++)
		s += (s8)a[i] * b[i];
	return s;
}

static void sums(unsigned *a, unsigned *b, int n)
{
	register u8 s = 1, t = 2;
	register int *p = (int *)a, *q = (int *)b;
	s8 down = 3, last = 0;
	int k = n;

	add(dot(p, q, n));
	while (k--) {
		s += (u8)*a++ * *b++;
		t = s + (u8)(unsigned)k * a[-1];
		down -= (s8)*p * *q;
		last = (s8)*p++ * *q++ + last;
		if (last < down)
			last += (s8)k * k;
	}
	add(s); add(t); add(down); add(last); add(a - (unsigned *)p + (b - (unsigned *)q));
}

/* Values wait while a pointer is stepped, or a word is written through one. */
static void steps(int *a, int *b, int n)
{
	int copy[WORDS + 1], *c = copy, *d = copy;
	register int *r = a;
	register int total = 0;

	while (n--) {
		total += *r++ - *b++;
		*c++ = (total ^ *a) + (*a++ & 0xff);
		total = (total << 1) + (*r * 3 - (*d++ = total + n));
		add((u8)(unsigned)total); add(d[-1]); add(r - a);
	}
}

int main(void)
{
	int i, j;
	static unsigned w1[WORDS + 1], w2[WORDS + 1];

#define ALL(call) for (i = 0; i < WORDS; i++) for (j = 0; j < WORDS; j++) { \
	unsigned a = words[i], b = words[j]; s8 c = (s8)((u8)b << 32 | a), d = (s8)((u8)a << 29 ^ b); \
	(void)c; (void)d; call; }
	ALL(add(both_signed(a, b))) show("signed");
	ALL(add(both_unsigned(a, b))) show("unsigned");
	ALL(add(mixed(a, b)); add(mixed2(a, b))) show("mixed");
	ALL(add(half1(c, b)); add(half2(a, d)); add(half3(d, a))) show("half");
	ALL(add(full(c, d)); add(square(c)); add(square4(a))) show("full");
	ALL(add(add_product(c, a, b)); add(sub_product(d, a, b))) show("add");
	ALL(add(high(a, b)); add(high2(a, b))) show("high");
	ALL(add(deep(a, b, a + 3, b - 5))) show("deep");
	ALL(constants(a, b, d)) show("constants");
	ALL(again(a, b)) show("again");
	for (i = 0; i <= WORDS; i++) {
		for (j = 0; j < WORDS; j++) {
			w1[j] = words[(i + j) % WORDS];
			w2[j] = words[(3 * j + i) % WORDS] ^ i;
		}
		sums(w1, w2, WORDS); steps((int *)w1, (int *)w2, WORDS);
	}
	show("sums");
	return 0;
}
