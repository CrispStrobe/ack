#include <errno.h>
#include <signal.h>
#include <stdio.h>

int main(void)
{
	errno = 0;
	if (signal(SIGINT, SIG_IGN) != SIG_ERR || errno != EINVAL)
		return 1;
	puts("signals unavailable");
	return 0;
}
