#include <stdio.h>
int data_val = 42;
int bss_val;
int main(void)
{
	int i, sum = 0;
	for (i = 0; i < 3; i++)
		sum += i;
	printf("int %d hex %x\n", 42, 0xbeef);
	printf("sum %d data %d bss %d\n", sum, data_val, bss_val);
	return 42;
}
