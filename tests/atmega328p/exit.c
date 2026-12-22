/* exit() from a nested call after longjmp, without stdio. */

#include <setjmp.h>
#include <stdlib.h>
#include <unistd.h>

static jmp_buf env;

static void leave(int status)
{
	if (status == 0)
		longjmp(env, 9);
	write(1, "exit\n", 5);
	exit(status);
}

int main(void)
{
	int status = setjmp(env);

	leave(status);
	return 1;
}
