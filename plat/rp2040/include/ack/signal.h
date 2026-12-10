#ifndef _ACK_SIGNAL_H
#define _ACK_SIGNAL_H

/* RP2040 is a bare board. These declarations describe the C library's
 * signal types without implying that the board delivers POSIX signals. */
typedef int sig_atomic_t;

/* The whole POSIX set, because the C library's sys/ layer references it; a
 * signal delivered on a bare board is fatal and no handler ever runs. */

#define SIGHUP		1
#define SIGINT		2
#define SIGQUIT		3
#define SIGILL		4
#define SIGTRAP		5
#define SIGABRT		6
#define SIGIOT		6
#define SIGBUS		7
#define SIGFPE		8
#define SIGKILL		9
#define SIGUSR1		10
#define SIGSEGV		11
#define SIGUSR2		12
#define SIGPIPE		13
#define SIGALRM		14
#define SIGTERM		15
#define SIGCHLD		17
#define SIGCLD		SIGCHLD
#define SIGCONT		18
#define SIGSTOP		19
#define SIGTSTP		20

#define _NSIG 32	/* biggest signal number + 1 */

#define SIG_DFL ((void (*)(int))0)
#define SIG_IGN ((void (*)(int))1)
#define SIG_ERR ((void (*)(int))-1)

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

/* sigprocmask */
#define SIG_BLOCK	0
#define SIG_UNBLOCK	1
#define SIG_SETMASK	2

#endif
