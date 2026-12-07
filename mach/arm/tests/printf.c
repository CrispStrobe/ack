/* T-S1 printf: the integer and string conversions the kit uses. */
#include <stdio.h>

int main(void)
{
	printf("dec=%d neg=%d uns=%u hex=%x HEX=%X oct=%o\n",
	    1234, -1234, 3456789012u, 0xbeef, 0xbeef, 0755);
	printf("char=%c str=%s width=[%5d] left=[%-5d] zero=[%05d]\n",
	    'Z', "ack", 42, 42, 42);
	printf("percent=%% done\n");
	return 0;
}
