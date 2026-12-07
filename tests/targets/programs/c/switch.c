/* switch over int values, with a default arm. */
#include <stdio.h>

static int classify(int n)
{
	switch (n) {
	case 0:
		return 10;
	case 1:
		return 11;
	case 2:
	case 3:
		return 12;
	default:
		return 99;
	}
}

int main(void)
{
	int i;

	for (i = 0; i < 6; ++i)
		printf("%d\n", classify(i));
	return 0;
}
