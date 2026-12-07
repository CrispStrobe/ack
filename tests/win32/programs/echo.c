#include <stdio.h>

/* Reads the standard input and writes it back: read() and write() on a
 * redirected handle. */

int main(void)
{
	int c;
	int n;

	n = 0;
	while ((c = getchar()) != EOF)
	{
		putchar(c);
		n++;
	}
	printf("echo: %d bytes\n", n);
	return 0;
}
