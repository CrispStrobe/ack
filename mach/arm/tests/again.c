/* A value that is loaded for a test and used again after it, bytes that are
 * compared with and without signs, and steps of pointers at the end of loops. */
#include <stdio.h>

struct pair { short a, b; };

int compare(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a - *b; }
int compare_back(const char *a, const char *b, int n) { while (n-- > 0 && *a == *b) { a--; b--; } return *a - *b; }
int equal(const char *a, const char *b) { return *a == *b ? 1 : 2; }
int less(const char *a, const char *b) { return *a < *b ? 1 : 2; }
int equal_int(const char *a, int b) { return *a == b ? 1 : 2; }
int equal_mixed(const char *a, const unsigned char *b) { return *a == *b ? 1 : 2; }
int equal_wide(const signed char *a, const short *b) { return *a == *b ? 1 : 2; }
int equal_short(const short *a, const short *b) { return *a == *b ? 1 : 2; }
int is_letter(const char *a) { return *a == 'x' ? 1 : *a == -56 ? 2 : 3; }
int negative(const char *a) { if (*a == 0) return 0; if (*a < 0) return *a; return 100 + *a; }
int kept(const char *a, const char *b) { int x = *a, y = *b; if (x == y) return x; return x * 1000 + y; }
int used_twice(const int *p) { if (*p != 0) return *p * 3; return 7; }
int stored(int *p, int *q) { if (*p != 0) { *q = 9; return *p; } return 7; }
int moved(const int *p) { if (*p != 0) { p++; return *p; } return *p + 5; }
int indexed(const int *p, int i) { if (p[i] > 4) return p[i] + p[i + 1]; return p[i] - 1; }
int members(const struct pair *p) { if (p->a == p->b) return p->a; if (p->a == 3) return p->b; return p->a - p->b; }
int spaces(const char *p) { int n = 0; while (*p == ' ' || *p == '\t') { p++; n++; } return n * 100 + *p; }
int other(const char *p, const char *q) { int n = 0; while (*p && *p != ',') { n += *q; q++; p++; } return n; }
int changed(volatile int *p) { if (*p != 0) return *p; return 1; }

int main(void)
{
	static const char *const words[] = { "", "a", "abc", "abd", "ab\310", "\310", "x", "\t  y", "b,c" };
	static const short shorts[] = { -56, 200, 97, 0, 120 };
	static const int numbers[] = { 0, 5, -3, 4, 11, 0 };
	static const struct pair pairs[] = { { 3, 3 }, { 3, -9 }, { -7, 3 }, { -1, -1 } };
	int i, k, n;

	for (i = 0; i < 9; i++) {
		const char *a = words[i];

		for (k = 0; k < 9; k++) {
			const char *b = words[k];

			printf(" %d %d%d%d%d", compare(a, b), equal(a, b), less(a, b),
			    equal_mixed(a, (const unsigned char *) b), equal_int(a, b[0]));
			printf(" %d", kept(a, b));
		}
		printf("\n%d %d %d %d\n", is_letter(a), negative(a), spaces(a), other(a, "\001\002\003\004"));
	}
	for (i = 0; i < 5; i++) {
		for (k = 0; k < 5; k++)
			printf("%d%d ", equal_wide((const signed char *) words[k + 1], &shorts[i]),
			    equal_short(&shorts[k], &shorts[i]));
		n = numbers[i];
		printf("%d %d %d ", used_twice(&numbers[i]), moved(&numbers[i]), indexed(numbers, i));
		printf("%d ", changed(&n));
		k = stored(&n, &n);
		printf("%d %d\n", k, n);
	}
	for (i = 0; i < 4; i++)
		printf("%d ", members(&pairs[i]));
	printf("%d %d\n", compare_back("xbc" + 2, "ybc" + 2, 9), compare_back("abc" + 2, "abc" + 2, 2));
	return 0;
}
