/* Compile with ack -mpdpv7 and run under UNIX V7. */
#include <errno.h>
#include <signal.h>
#include <stdio.h>

#define V7_SIGKILL 9

static void handler(int signum)
{
	(void) signum;
}

int main(void)
{
	/* This number is rejected before the wrapper makes a system call. */
	errno = 0;
	if (signal(-1, handler) != SIG_ERR || errno != EINVAL)
		return 1;

	/* UNIX V7 rejects this request after the wrapper saves the handler. */
	errno = 0;
	if (signal(V7_SIGKILL, handler) != SIG_ERR || errno != EINVAL)
		return 2;

	if (signal(SIGINT, handler) == SIG_ERR || signal(SIGINT, SIG_DFL) != handler)
		return 3;

	puts("PDP-11 signal errors preserve the stack");
	return 0;
}
