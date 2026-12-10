#include <setjmp.h>
#include "lib.h"

/* ON ERROR: the trap line and the jump back into main's setjmp. A member
 * apart from trap.c, so that the code shared within a module (the back
 * end's common tails) cannot make _trap reach longjmp in a program
 * without ON ERROR. */

extern int _trpline;
extern jmp_buf trpbuf;
extern void (*_trpjump)(int);

static void trpjump(int line)
{
	longjmp(trpbuf, line);
}

void _trpset(int nr)
{
	_trpline = nr;
	_trpjump = trpjump;
}

void _settrap(int nr)
{
	_trpline = nr;
	_trpjump = trpjump;
}
