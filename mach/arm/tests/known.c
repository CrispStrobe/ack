/* Constants of two words, small numbers as operands, and branches whose
 * outcome is known on some of the paths. */
#include <stdio.h>

typedef long long L;
typedef unsigned long long U;

L count(L n, int k) { n++; if (k & 1) n--; if (k & 2) n += 10; return n - 1; }
L big(L n) { return (n ^ 0x7fffffffffffffffLL) + (n & -0x7fffffffffffffffLL - 1); }
L minus(L n) { return n * 3 + -1LL; }
L mixed(L n) { return n + 0x12345678000000ffLL - 0xff000000LL; }

int order(L a, L b) { return a < b ? -1 : a > b; }
int below(U a, U b) { return a < b; }
int limits(L a) { return (a >= 10) + 2 * (a <= -1) + 4 * (a == 0) + 8 * (a != 1); }

int state(const char *s)
{
	int found = 0, n = 0;

	while (*s) {
		if (*s == 'a')
			found = 1;
		else if (*s == 'b')
			found = 0;
		else if (*s == 'c')
			found = -1;
		if (found > 0)
			n += 3;
		if (found == 0)
			n ^= 5;
		s++;
	}
	return n;
}

int small(int a, int b)
{
	int r = (255 - a) ^ (b & 255);

	r += 256 - b;
	r |= 1;
	return r - 255 + (a < 0 ? 0 - b : b - 1);
}

int digit(unsigned char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'a' && c <= 'f')
		return c - 'a' + 10;
	return -1;
}

void put(void *p, int n) { *(char *)p = n; }

/* parts of a word that change between two loads */
int parts(int a, signed char c, unsigned short h)
{
	short t = a;
	char *p = (char *)&t;
	int r = c + h + t;

	put(&c, a);
	r = r * 7 + c;
	c++;
	r = r * 7 + c + (unsigned char)c;
	p[1] = 5;
	r = r * 7 + t;
	*(char *)&h = 9;
	return r * 7 + h + t + (signed char)h;
}

int main(void)
{
	static L v[] = { 0, 1, -1, 10, 9, 0x100000000LL, -0x100000000LL,
	    0x7fffffffffffffffLL, 0xffffffffLL };
	int i, j;

	for (i = 0; i < 9; i++) {
		L a = count(v[i], i), b = big(v[i]), c = minus(v[i]), d = mixed(v[i]);

		printf("%x %x %x %x %x %x %x %x %d", (int)(a >> 32), (int)a,
		    (int)(b >> 32), (int)b, (int)(c >> 32), (int)c,
		    (int)(d >> 32), (int)d, limits(v[i]));
		for (j = 0; j < 9; j++)
			printf(" %d", 2 * order(v[i], v[j]) + below(v[i], v[j]));
		printf("\n");
	}
	printf("%d %d %d %d\n", state("abcabxc"), state("aaxxbbx"), state("cab"), state(""));
	printf("%d %d %d\n", small(3, 4), small(-70000, 300), small(255, -1));
	for (i = 0; i < 6; i++)
		printf("%d %d ", digit("09af/g"[i]), parts(i * 77777, 125 + i, 65533 + i));
	printf("\n");
	return 0;
}
