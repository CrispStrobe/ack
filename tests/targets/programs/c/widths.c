/* printf of negative values and of field widths. */
#include <stdio.h>

int main(void)
{
	printf("%d %d %d\n", -42, 42, -7);
	printf("[%5d][%-5d][%4d]\n", 42, -42, -7);
	printf("[%6d][%1d]\n", -12345, 7);
	printf("%d\n", 0 - 32767);
	return 0;
}
