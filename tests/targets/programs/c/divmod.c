/* Integer division and remainder signs for four sign combinations. */
#include <stdio.h>

static void pair(int a, int b)
{
	printf("%d/%d=%d %d/%d=%d\n", a, b, a / b, a, b, a % b);
}

int main(void)
{
	pair(-7, 3);
	pair(7, -3);
	pair(-7, -3);
	pair(7, 3);
	return 0;
}
