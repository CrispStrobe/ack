/* 64-bit variables that are kept in two registers, and those that must stay
 * in memory: volatile, or with their address taken. */
#include <stdio.h>

typedef long long L;
typedef unsigned long long U;

void show(U v)
{
	printf("%x:%x ", (unsigned)(v >> 32), (unsigned)v);
}

/* parameters that change */
U mix(U a, U b, int n)
{
	U h = a;

	while (n-- > 0) {
		h ^= b;
		h += a;
		a = h << 3 | h >> 61;
		b -= h;
	}
	return h ^ b;
}

/* two variables change places */
U gcd(U a, U b)
{
	while (b != 0) {
		U t = a % b;

		a = b;
		b = t;
	}
	return a;
}

/* the value lives across a call */
L sum(L n)
{
	L rest = n - 0x40000000LL;

	if (n <= 0)
		return n;
	return sum(rest) + n * 3 - rest;
}

void change(L *p)
{
	*p = *p * 5 - 1;
}

/* the address of one of them is taken */
L taken(L a, L b)
{
	L x = a + b, y = a - b;

	change(&x);
	y ^= x;
	change(&b);
	return x + y + b;
}

/* only one word is used */
unsigned words(U v, U w)
{
	unsigned low = (unsigned)v, high = (unsigned)(w >> 32);

	v = w;
	w = (U)low << 32 | high;
	return low ^ high ^ (unsigned)v ^ (unsigned)(w >> 32);
}

U in_memory(U v)
{
	volatile U x = v;
	int i;

	for (i = 0; i < 3; i++)
		x += x >> 7;
	return x;
}

/* more of them than there are registers */
U many(U a, U b, U c, U d)
{
	U e = a + b, f = b + c, g = c + d, h = d + a;
	int i;

	for (i = 0; i < 6; i++) {
		a += e ^ f; b += f ^ g; c += g ^ h; d += h ^ a;
		e = e * 3 + b; f = f * 5 + c; g = g * 7 + d; h = h * 9 + a;
	}
	return a ^ b ^ c ^ d ^ e ^ f ^ g ^ h;
}

/* the low word directly before the negation */
L negative(int i, L a, L b)
{
	do
		a = -b;
	while (i-- > 0);
	return a;
}

/* constants, one word at a time */
void numbers(L v)
{
	show(v + 1); show(v - 1); show(v + 0x100000000LL); show(v & 0xffffffff00000000LL);
	show(v | -0x100000000LL); show(v ^ 0x80000000LL); show(v * 0x123456789abcdefLL);
	show(v & 0x7fffffff80000001LL); show(-1LL); show(0x8000000000000000ULL);
	printf("%d %d %d %d ", v < 0, v > 0xffffffffLL, v >= -0x80000000LL, v == 0x80000000LL);
	printf("%d %d\n", (U)v < 0x80000000ULL, (U)v > 0xffffffff00000000ULL);
}

int main(void)
{
	static const L values[] = { 0, 1, -1, 0x80000000LL, 0xffffffffLL, 0x100000000LL,
		-0x100000000LL, 0x123456789abcdefLL };
	int i;

	for (i = 0; i < 8; i++) {
		U v = values[i], w = values[(i + 3) & 7];

		show(mix(v, w, i)); show(gcd(v, w)); show(taken(v, w)); show(in_memory(v));
		show(many(v, w, v + w, 3)); show(sum(v >> 33));
		show(negative(i, w, v));
		printf("%x\n", words(v, w));
		numbers(v);
	}
	return 0;
}
