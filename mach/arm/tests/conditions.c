/* The value of a comparison, straight into its variable */
#include <stdio.h>

unsigned counted;
int count(int x) { counted += x; return x; }

int both(int a, int b)
{
	int less = a < b, equal = a == b, negative = count(a) < 0;
	int above = (unsigned)a > (unsigned)b;

	count(b);
	return less * 1000 + equal * 100 + negative * 10 + above;
}

int is_equal(int a, int b) { return a == b; }
int not_less(int a, int b) { return a >= b; }

/* the variable is one side of the comparison */
int itself(int a, int b)
{
	a = a < b;
	b = b > a;
	return a * 2 + b;
}

/* the value is used twice */
int twice(int a, int b)
{
	int x, y;

	x = y = count(a) <= b;
	count(x);
	return x + y * 4;
}

int in_loop(const int *p, int n)
{
	int last = 0, changes = 0, now;

	while (n-- > 0) {
		now = *p++ >= 0;
		if (now != last)
			changes++;
		last = now;
	}
	return changes * 2 + last;
}

int main(void)
{
	static const int v[] = { 0, 1, -1, 7, -7, 2147483647, -2147483647 - 1 };
	int i, j;

	for (i = 0; i < 7; i++) {
		for (j = 0; j < 7; j++)
			printf("%d/%d/%d/%d/%d ", both(v[i] / 2, v[j] / 2), is_equal(v[i], v[j]),
			    not_less(v[i], v[j]), itself(v[i], v[j]), twice(v[i] / 4, v[j] / 4));
		printf("%d\n", in_loop(v, i + 1));
	}
	printf("%u\n", counted);
	return 0;
}
