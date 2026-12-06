#ifndef _ACK_SIGNAL_H
#define _ACK_SIGNAL_H

typedef int sig_atomic_t;

#define SIGINT 2
#define SIGILL 4
#define SIGABRT 6
#define SIGFPE 8
#define SIGSEGV 11
#define SIGTERM 15

#define _NSIG 16	/* biggest signal number + 1 */

#define SIG_DFL ((void (*)(int))0)
#define SIG_IGN ((void (*)(int))1)

/* The C library's <unistd.h> declares sigaction() and sigprocmask(); a signal
 * delivered on a bare board is fatal, so nothing in libsys implements them.
 * The types exist so that the declarations parse.  <unistd.h> takes the
 * `struct sigaction;` branch only when this header is not found. */

typedef unsigned long sigset_t;

struct sigaction
{
	void (*sa_handler)(int);
	sigset_t sa_mask;
	int sa_flags;
};

#define SA_NOCLDSTOP 1

#endif
