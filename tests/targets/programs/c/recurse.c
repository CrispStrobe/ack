/* Recursion depth probe: sum 1..n recursively and report the depth. */
#include <stdio.h>

static int depth_seen;

static int total(int n, int depth)
{
	if (depth > depth_seen)
		depth_seen = depth;
	if (n == 0)
		return 0;
	return n + total(n - 1, depth + 1);
}

int main(void)
{
	int sum = total(60, 1);

	printf("%d %d\n", sum, depth_seen);
	return 0;
}
