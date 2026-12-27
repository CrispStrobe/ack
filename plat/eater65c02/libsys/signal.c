#include <errno.h>
#include <signal.h>

/* BASIC probes each signal at startup. The board has no signal service. */
sighandler_t signal(int signum, sighandler_t handler)
{
	(void)signum;
	(void)handler;
	errno = EINVAL;
	return SIG_ERR;
}
