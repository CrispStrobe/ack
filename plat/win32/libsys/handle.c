/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include "win32.h"

/*
 * Windows has no file descriptors.  This program's descriptors 0, 1 and 2
 * stand for the console (or whatever the standard handles were redirected
 * to); anything else is a handle passed to us as a descriptor.
 */

HANDLE win32_handle(int fd)
{
	switch (fd)
	{
		case 0:
			return k32_GetStdHandle(WIN32_STD_INPUT);
		case 1:
			return k32_GetStdHandle(WIN32_STD_OUTPUT);
		case 2:
			return k32_GetStdHandle(WIN32_STD_ERROR);
		default:
			return (HANDLE)fd;
	}
}
