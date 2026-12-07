#include <stdio.h>

static int classify(int c)
{
	switch (c) {
	case 0: return 100;
	case 1: return 101;
	case 2: return 102;
	case 3: return 103;
	case 4: return 104;
	case 5: return 105;
	case 10: return 200;
	case 20: return 300;
	case 100: return 400;
	default: return -1;
	}
}

static const char *name(int n)
{
	switch (n) {
	case 'a': return "alpha";
	case 'b': return "beta";
	case 'g': return "gamma";
	default: return "?";
	}
}

int main(void)
{
	int i;
	int vals[] = {0, 1, 2, 3, 4, 5, 10, 20, 100, 7};

	for (i = 0; i < (int)(sizeof vals / sizeof vals[0]); i++)
		printf("%d -> %d\n", vals[i], classify(vals[i]));
	printf("%s %s %s %s\n", name('a'), name('b'), name('g'), name('z'));
	return 0;
}
