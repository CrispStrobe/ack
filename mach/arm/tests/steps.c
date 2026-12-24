/* Pointers that step before a load or store, and characters that are
 * computed and stored. */
#include <stdio.h>

static char text[40], other[40];
static int words[12];

int length(const char *p) { const char *q = p; while (*q) q++; return q - p; }
int find(const char *p, int c) { while (*p != c) { if (!*p) return -1; p++; } return *p + p[1]; }
int down(const char *p, const char *start) { int n = 0; while (p > start) { p--; n = n * 3 + *p; } return n; }
int before(const int *p) { int n = 0; while (*p >= 0) { n += *p; p += 2; } return n - p[1]; }
int far(int *p) { p += 5; *p = 7; p -= 3; *p += 9; p += 1; return *p + p[2] * p[-1]; }
void chain(int **p, int v) { int *q = *p; q++; *q = v; *p = q; }

int skip(const char *p, int n)
{
	const char *q = p;

	if (n & 1)
		goto test;
	do {
		q++;
test:
		if (*q == 'x')
			n += 100;
	} while (*q && n++ < 500);
	return n + (q - p);
}

void fill(char *p, int n, int k)
{
	int i;

	for (i = 0; i < n; i++)
		p[i] = (char)('a' + i * k % 26);
	p[n] = 0;
}

void high(signed char *p, short *h, int n)
{
	int i;

	for (i = 0; i < n; i++) {
		p[i] = (signed char)(n * 77 + i * 129);
		h[i] = (short)(p[i] * 1025 * n);
	}
}

int main(void)
{
	short h[9];
	int i, *w = words;

	fill(text, 30, 7);
	fill(other, 11, 23);
	printf("%s %s %d %d\n", text, other, length(text), length(text + 30));
	printf("%d %d %d\n", find(text, 'v'), find(other, '!'), down(text + 9, text));
	for (i = 0; i < 9; i++)
		chain(&w, i * 5 - (i == 7) * 90);
	printf("%d ", before(words + 2));
	printf("%d %d\n", far(words), (int)(w - words));
	printf("%d %d %d\n", skip("axbxc", 0), skip("axbxc", 1), skip("", 1));
	high((signed char *)other, h, 9);
	for (i = 0; i < 9; i++)
		printf("%d %d ", ((signed char *)other)[i], h[i]);
	printf("\n");
	return 0;
}
