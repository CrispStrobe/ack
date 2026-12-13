/* A rolling hash of two copies of the byte alphabet. */
#include <stdio.h>

int main(void)
{
	unsigned h = 0;
	int i;
	for (i = 0; i < 512; i++)
		h = 31u * h + (i & 255);
	printf("%u\n", h);
	return 0;
}
