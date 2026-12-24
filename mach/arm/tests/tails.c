/* Paths that end in the same way */
#include <stdio.h>

int log_sum;
int note(int a, int b) { log_sum = log_sum * 3 + a * 5 + b; return a - b; }
long long wide(int a) { return a * 3000000000LL; }

int both_call(int x, int y)
{
	int r;

	if (x > y)
		r = note(x, 7);
	else
		r = note(y, 7);
	return r + x;
}

int only_the_last(int x, int *p)
{
	if (x & 1) {
		p[0] = x;
		p[1] = 5;
	} else {
		p[2] = x;
		p[1] = 5;
	}
	return p[0] + p[1] * p[2];
}

long long wide_result(int x)
{
	if (x < 3)
		return wide(x);
	else if (x < 6)
		return wide(x + 1);
	return -wide(x);
}

int cases(int x)
{
	int r = 0;

	switch (x) {
	case 0: note(1, 2); r = 4; break;
	case 1: note(3, 2); r = 4; break;
	case 2: note(1, 2); r = 5; break;
	case 3: r = 4; break;
	case 4: note(1, 2); r = 4; break;
	case 5: break;
	default: note(1, 2); note(1, 2); r = 4;
	}
	return r * 2 + log_sum % 100;
}

int in_loop(int n)
{
	int i, s = 0;

	for (i = 0; i < n; i++) {
		if (i % 3 == 0) {
			s += i;
			note(s, i);
			continue;
		}
		if (i % 3 == 1)
			s ^= 5;
		else
			s += i;
		note(s, i);
	}
	return s;
}

int empty_branch(int x)
{
	if (x == 3)
		log_sum = 1;
	else
		log_sum = 1;
	return x;
}

int main(void)
{
	int a[3] = { 1, 2, 3 }, i;

	for (i = 0; i < 8; i++) {
		long long w = wide_result(i);

		printf("%d %d %d %d ", both_call(i, 4), only_the_last(i, a), cases(i), in_loop(i));
		printf("%d %d %d\n", (int)(w >> 32), (int)w, log_sum);
		if (i == 4)
			empty_branch(i);
		log_sum %= 1000;
	}
	return 0;
}
