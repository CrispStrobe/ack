/* Functions with switches: tables of both kinds, in loops, two in one
 * function, and values that a case needs. */
#include <stdio.h>

int state(const char *s)
{
	int n = 0, at = 1, total = 0;

	while (*s) {
		int c = *s++;

		switch (at) {
		case 1: at = c == 'a' ? 2 : 3; total += 5; break;
		case 2: at = c == 'b' ? 4 : 1; total ^= 9; break;
		case 3: at = 5; /* fall through */
		case 4: total = total * 3 + c; at = 1; break;
		case 5: return total - n;
		case 6: n--; break;
		case 7: n = -n; break;
		default: at = 1; n++;
		}
	}
	return total + n;
}

int two(int a, int b, int c)
{
	int r = a - b;

	switch (a) {
	case 10: r += c; break;
	case 200: r -= c; break;
	case 3000: r = c - r; break;
	case -40000: c = -c; break;
	case -1: r = 1;
	}
	switch (b) {
	case 0: return r;
	case 1: return r + c;
	case 2: return r * c;
	case 3: r = -1; break;
	case 4: r = c; break;
	case 5: r += 2;
	case 6: r += 3;
	}
	return r == -1 ? c : r;
}

int wide(long long v, int n)
{
	int i, sum = n;

	for (i = 0; i < 3; i++)
		switch (v + i) {
		case 0x100000000LL: sum += 1; break;
		case 0x100000001LL: sum *= 3; break;
		case 0x100000002LL: sum -= 7; continue;
		case 5: sum = 99; break;
		default: sum ^= i;
		}
	return sum;
}

int limits(int c)
{
	int n = 0;

	if (c == -1)
		n = 1;
	if (c < -255)
		n += 2;
	if (c > -256)
		n += 4;
	if ((unsigned)c >= -3u)
		n += 8;
	return n;
}

int main(void)
{
	static const int a[] = { 10, 200, 3000, -40000, -1, 7 };
	int i, j;

	printf("%d %d %d\n", state("abcaabbca"), state("xyzaba"), state(""));
	for (i = 0; i < 6; i++) {
		for (j = -1; j < 8; j++)
			printf("%d ", two(a[i], j, i + 20));
		printf("\n");
	}
	printf("%d %d %d\n", wide(0x100000000LL, 4), wide(4, 1), wide(0xffffffffLL, 8));
	printf("%d %d %d %d %d %d\n", limits(-1), limits(-255), limits(-256),
	    limits(-3), limits(-4), limits(0));
	return 0;
}
