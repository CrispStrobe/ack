/* 64-bit shifts by a constant, comparisons and logic, also with the same
 * value in both operands. */
#include <stdio.h>

typedef long long L;
typedef unsigned long long U;

static unsigned sum;

void add(U v)
{
	sum = sum * 31 + (unsigned)v;
	sum = sum * 31 + (unsigned)(v >> 32);
}

void shifts(U u)
{
	L s = u;

	add(u << 0); add(u >> 0); add(s >> 0);
	add(u << 1); add(u >> 1); add(s >> 1);
	add(u << 8); add(u >> 8); add(s >> 8);
	add(u << 31); add(u >> 31); add(s >> 31);
	add(u << 32); add(u >> 32); add(s >> 32);
	add(u << 33); add(u >> 33); add(s >> 33);
	add(u << 63); add(u >> 63); add(s >> 63);
	add(u + (u << 0)); add((u >> 0) - u); add((s >> 0) ^ s);
	add(u + (u << 1)); add((u >> 1) - u); add((s >> 1) ^ s);
	add(u + (u << 8)); add((u >> 8) - u); add((s >> 8) ^ s);
	add(u + (u << 31)); add((u >> 31) - u); add((s >> 31) ^ s);
	add(u + (u << 32)); add((u >> 32) - u); add((s >> 32) ^ s);
	add(u + (u << 33)); add((u >> 33) - u); add((s >> 33) ^ s);
	add(u + (u << 63)); add((u >> 63) - u); add((s >> 63) ^ s);
}

/* the parts of one value in other places */
void shared(U u)
{
	U t;
	L s = u;

	add((u << 32) & u); add(u & (u << 32));
	add((u >> 32) | u); add(u | (u >> 32));
	add((s >> 32) ^ s); add(s ^ (s >> 32));
	add((u << 32) - u); add(u - (u << 32));
	add((s >> 32) - s); add(s - (s >> 32));
	add((u << 32 | u >> 32) & u);
	t = u * 3; add((t << 32) & t); add(~t & t << 1); add(t);
	t = u + 7; add((t << 32 | t >> 32) & t); add(~t ^ t >> 32); add(t);
	t = u - 9; add(((t << 32) < t) + 2 * (t < (t >> 32)) + 4 * (t == (t << 32)));
	add(t & (L)(int)t); add((L)(int)t < (L)t); add(-t ^ t);
}

void logic(U a, U b)
{
	add(a & b); add(a | b); add(a ^ b); add(~a); add(a & ~b);
	add(a & 0xff); add(a | 0xff00000000ULL); add(a ^ -1LL); add(a & 0xffffffffULL);
	add(~a & 0x12345678ffff0000LL);
}

int signs(L a, L b)
{
	int n = 0;

	if (a < b) n |= 1;
	if (a <= b) n |= 2;
	if (a > b) n |= 4;
	if (a >= b) n |= 8;
	if (a == b) n |= 16;
	if (a != b) n |= 32;
	n += 64 * (a < b) + 128 * (a <= b) + 256 * (a > b) + 512 * (a >= b);
	n += 1024 * (a == b) + 2048 * (a != b);
	return n;
}

int plain(U a, U b)
{
	int n = 0;

	if (a < b) n |= 1;
	if (a <= b) n |= 2;
	if (a > b) n |= 4;
	if (a >= b) n |= 8;
	n += 16 * (a < b) + 32 * (a <= b) + 64 * (a > b) + 128 * (a >= b);
	while (a > b) { a >>= 1; n += 256; }
	return n;
}

int constants(L a)
{
	int n = 0;

	if (a < 0) n |= 1;
	if (a > 0) n |= 2;
	if (a <= 0) n |= 4;
	if (a >= 0) n |= 8;
	if (a) n |= 16;
	if (!a) n |= 32;
	if (a < 100) n |= 64;
	if (a > -100) n |= 128;
	if ((U)a > 0x7fffffffffffffffULL) n |= 256;
	if ((U)a >= 0xffffffffULL) n |= 512;
	if (a == -1) n |= 1024;
	return a < -5 ? -n : n;
}

int main(void)
{
	static L v[] = { 0, 1, -1, 2, 99, 0x7fffffffLL, 0x80000000LL, 0xffffffffLL,
	    0x100000000LL, -0x80000000LL, -0x100000000LL, 0x7fffffffffffffffLL,
	    -0x7fffffffffffffffLL - 1, 0x123456789abcdef0LL, -0x123456789abcdefLL,
	    0x500000003LL, 0x300000005LL };
	int i, j;

	for (i = 0; i < 17; i++) {
		shifts(v[i]);
		printf("%x ", sum);
		shared(v[i]);
		printf("%x ", sum);
		for (j = 0; j < 17; j++) {
			logic(v[i], v[j]);
			sum = sum * 33 + signs(v[i], v[j]);
			sum = sum * 33 + plain(v[i], v[j]);
		}
		printf("%x %d\n", sum, constants(v[i]));
	}
	return 0;
}
