/* Returning from main must leave the EM stack in RAM for exit handlers. */
#include <stdio.h>
#include <stdlib.h>

static void cleanup(void)
{
	volatile int value = 42;

	if (value == 42)
		puts("cleanup ok");
}

int main(void)
{
	return atexit(cleanup);
}
