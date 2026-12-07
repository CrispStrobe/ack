/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * ExitProcess ends the process then and there; the exit code it is given is
 * the one the command interpreter sees.  It does not return, but the loop
 * keeps the compiler and the linker happy.
 */

void _exit(int status)
{
	k32_ExitProcess(status);

	for (;;)
		;
}
