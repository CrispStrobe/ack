/* Two comparisons with constants that become one */
#include <limits.h>
#include <stdio.h>

int digit(int c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'A' && c < 'G')
		return c - 'A' + 10;
	return -1;
}

int from_zero(int x) { if (x >= 0 && x < 60) return x + 3; return -x; }
int outside(int x) { if (x < 2 || x > 36) return 7; return x * 2; }
int outside_zero(int x) { if (x < 0 || x >= 255) return 7; return x * 2; }

/* the difference must not replace a value that is still needed */
int needed(int x, int y)
{
	int d = y;

	if (x >= 5 && x <= 260)
		d = x - 5;
	return d * 3 + x;
}

/* both branches go to different places */
int three_ways(int x)
{
	if (x < 10)
		return 1;
	if (x > 20)
		return 2;
	return 3;
}

/* not a range */
int empty(int x) { if (x >= 9 && x <= 3) return 1; return 0; }
int one_value(int x) { if (x >= 9 && x <= 9) return 1; return 0; }
int far(int x) { if (x >= 1 && x <= 100000) return x; return 0; }
int below(int x) { if (x >= -3 && x <= 4) return x + 10; return 0; }
int is_unsigned(unsigned x) { if (x >= 3 && x <= 40) return x; return 0; }

int number(const char *s)
{
	int n = 0;

	for (; *s >= '0' && *s <= '9'; s++)
		n = n * 10 + (*s - '0');
	return n * 256 + *s;
}

int all(int x)
{
	int h = digit(x);

	h = h * 31 + from_zero(x) % 1000;
	h = h * 31 + outside(x) % 1000;
	h = h * 31 + outside_zero(x) % 1000;
	h = h * 3 + three_ways(x);
	h = h * 3 + empty(x) + one_value(x);
	h = h * 31 + far(x) % 1000 + below(x);
	return h + is_unsigned(x);
}

int main(void)
{
	static const int limits[] = { INT_MIN + 1, INT_MIN + 48, INT_MIN + 60, INT_MAX - 1, INT_MAX,
		100000, 100001, -100000 };
	int i, sum = 0;

	for (i = -300; i < 300; i++) {
		sum = (sum * 5 + all(i) + needed(i, 77)) % 1000003;
		if (i % 60 == 0)
			printf("%d ", sum);
	}
	printf("\n");
	for (i = 0; i < 8; i++)
		printf("%d ", all(limits[i]));
	for (i = '/'; i <= 'H'; i++)
		printf("%d ", digit(i));
	printf("%d %d %d\n", number("1207/"), number(":"), number("99"));
	return 0;
}
