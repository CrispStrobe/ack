#include <stdio.h>

static int classify(int c)
{
	switch (c) {
	case 'a':
		return 1;
	case 'b':
		return 2;
	case 'c':
	case 'd':
		return 3;
	case 'e':
		return 4;
	default:
		return -1;
	}
}

int main(void)
{
	const char *s = "abcdefgz";
	int i;

	for (i = 0; s[i]; i++)
		printf("%c %d\n", s[i], classify(s[i]));
	return 0;
}
