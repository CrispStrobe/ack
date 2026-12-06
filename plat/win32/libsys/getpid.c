/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * A Windows process has a process id too; the C library only uses it to seed
 * things like mktemp() and Modula-2's random numbers.
 */

pid_t getpid(void)
{
	return (pid_t)k32_GetCurrentProcessId();
}
