/* $Source: /cvsroot/tack/Ack/plat/linux386/libsys/signal.c,v $
 * $State: Exp $
 * $Revision: 1.1 $
 */

#include <stdlib.h>
#include <unistd.h>
#include <signal.h>
#include "libsys.h"

/* The kernel's own signal() is missing on some machines, so this uses
 * sigaction() with the flags that make it behave like signal(). (linuxppc has
 * its own version of this file.) */

struct action
{
#ifdef __mips
	unsigned long flags;
	sighandler_t handler;
	unsigned long mask[4];
#else
	sighandler_t handler;
	unsigned long mask[1];
	unsigned long flags;
	void (*restorer)(void);
#endif
};

#if defined __arm || defined __mips
#define BRIDGE

/* The kernel passes the signal in a register, but ACK expects arguments on the
 * stack. It calls _sigbr() in sigbridge.s, and that calls _sigrun(). */

static sighandler_t handlers[32];

extern void _sigbr(int signum);

void _sigrun(int signum)
{
	if (signum > 0 && signum < 32 && handlers[signum])
		handlers[signum](signum);
}
#endif

#ifdef __arm
#define SA_ONSTACK 0x08000000UL
#ifndef __NR_sigaltstack
#define __NR_sigaltstack 186
#endif

/* See sigbridge.s for the stack. */
extern char _sigstk[4096];

struct stack
{
	char* base;
	int flags;
	unsigned long size;
};
#endif

sighandler_t signal(int signum, sighandler_t handler)
{
	struct action new, old;
#ifdef BRIDGE
	sighandler_t before;
	int bridge = signum > 0 && signum < 32 && handler != SIG_DFL
	    && handler != SIG_IGN && handler != SIG_ERR;
#endif
#ifdef __arm
	static struct stack stack;

	stack.base = _sigstk;
	stack.size = sizeof(_sigstk);
	if (bridge && _syscall(__NR_sigaltstack, (quad) &stack, 0, 0) == (quad) -1)
		return SIG_ERR;
#endif

	new.handler = handler;
	new.flags = SA_NODEFER | SA_RESETHAND;
	new.mask[0] = 0;
#ifdef __mips
	new.mask[1] = new.mask[2] = new.mask[3] = 0;
#else
	new.restorer = 0;
#endif
#ifdef __arm
	if (bridge)
	{
		/* The bridge allows the signals again. */
		new.flags |= SA_ONSTACK;
		new.mask[0] = ~0UL;
	}
#endif
#ifdef BRIDGE
	if (bridge)
	{
		before = handlers[signum];
		handlers[signum] = handler;
		new.handler = _sigbr;
	}
	else if (signum > 0 && signum < 32)
		before = handlers[signum];
#endif

	if (_syscall(__NR_sigaction, signum, (quad) &new, (quad) &old) == (quad) -1)
	{
#ifdef BRIDGE
		if (bridge)
			handlers[signum] = before;
#endif
		return SIG_ERR;
	}
#ifdef BRIDGE
	if (old.handler == _sigbr)
		return before;
#endif
	return old.handler;
}
