/* Loops that count down to 0, a sum with a negated value, and the same
 * comparison twice. */
#include <stdio.h>

#define LOWEST	(-2147483647 - 1)

int calls;

int not_zero(int n, int *left) { int c = 0; while (n--) if (++c > 9) break; *left = n; return c; }
int above(int n, int *left) { int c = 0; while (n-- > 0) if (++c > 9) break; *left = n; return c; }
int above_unsigned(unsigned n, int *left) { int c = 0; while (n-- > 0) if (++c > 9) break; *left = n; return c; }
int until(int n, int *left) { int c = 0; do if (++c > 9) break; while (n-- != 0); *left = n; return c; }
int once(int n, int *left) { int c = 1; if (n--) c = 2; *left = n; return c; }
int positive(int n, int *left) { int c = 1; if (n-- > 0) c = 2; *left = n; return c; }
int not_positive(int n, int *left) { int c = 1; if (n-- <= 0) c = 2; *left = n; return c; }
int kept(int n, int *left) { int c = 0, old; while ((old = n--) > 0) if ((c += old) > 50) break; *left = n + old; return c; }

void copy(char *to, const char *from, unsigned n) { while (n--) *to++ = *from++; }

char *back(char *p, int size, int n) { while (n-- > 0) { p += -size; calls++; } return p; }
int minus(int a, int b, int c) { int t = -b; return (a + t) * c + (t + c); }
int same(int a) { int t = -a; return t + t; }
int order(int a, int b) { calls++; return a > b ? 1 : a >= b ? 2 : a < b ? 3 : 4; }
int sign(int a) { if (a > 0) return 5; if (a == 0) return 6; return a < -7 ? 7 : 8; }

int main(void)
{
	static int (*const loops[])(int, int *) = {
		not_zero, above, until, once, positive, not_positive, kept
	};
	static const int values[] = { 0, 1, 2, 7, 12, -1, -5, LOWEST, LOWEST + 1, 2147483647 };
	char a[20] = "0123456789abcdef", b[20] = "...................";
	int i, k, left, c;

	for (i = 0; i < 10; i++) {
		for (k = 0; k < 7; k++) {
			c = loops[k](values[i], &left);
			printf("%d:%d ", c, left);
		}
		c = above_unsigned(values[i], &left);
		printf("%d:%d %d %d\n", c, left, order(values[i], 2), sign(values[i]));
	}
	copy(b, a, 0);
	copy(b + 1, a, 1);
	copy(b + 3, a, 5);
	printf("%s %d\n", b, (int) (back(a + 16, 3, 4) - a));
	printf("%d %d %d %d", minus(9, 4, 3), minus(-1, 7, 2), same(21), order(3, 3));
	printf(" %d\n", calls);
	return 0;
}
