/* The old value of n++ and p++ is used, and the new one before or after it. */
#include <stdio.h>

int array[12];
char bytes[12];

int fill(int v) { int n = 0; do bytes[n++] = (char) ('0' + v % 10); while (v /= 10); return n; }
int words(int v) { int n = 0; while (v) { array[n++] = v; v >>= 1; } return n; }
int down(int n, int v) { while (n > 0) array[n--] = v++; return n; }
int twice(int n) { int old = n++; return old * n; }
int both(int n) { int old = n++; array[old] = old + 5; return array[old] + n; }
int later(int n, int k) { int old = n; n += 3; k *= old; k += 7; return k - n; }
int choice(int n, int k) { int old = n++; if (k) old = 50; return old + n; }
int copied(int n) { int i = 0; while (i < n) { int v = array[i + 1]; array[i++] = v; } return i; }
int pairs(int n) { int i = 0; while (n--) { array[i++] = n; array[i++] = -n; } return i; }
char *put(char *p, int c) { *p++ = (char) c; *p++ = (char) (c + 1); *p = 0; return p; }

static void show(int result)
{
	int i;

	printf("%d:", result);
	for (i = 0; i < 12; i++) {
		printf(" %d", array[i]);
		array[i] = i * i;
	}
	printf("\n");
}

int main(void)
{
	show(words(1000));
	show(down(7, 40));
	show(both(4));
	show(copied(9));
	show(pairs(5));
	show(twice(6) + later(3, 9) + choice(2, 0) * 100 + choice(2, 1) * 10000);
	printf("%d %s\n", fill(70519), bytes);
	*put(bytes + 2, 'x') = '!';
	printf("%s\n", bytes);
	return 0;
}
