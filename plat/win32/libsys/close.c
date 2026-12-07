/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * There is no open() on this port yet, so nothing can own a handle that needs
 * closing; the Pascal runtime links against close() all the same.  Closing a
 * standard descriptor is a no-op, and a descriptor that carries a real handle
 * (currently only made by hand) is closed with CloseHandle.
 */

int close(int fd)
{
	HANDLE handle;

	if (fd >= 0 && fd <= 2)
		return 0;

	handle = (HANDLE)fd;
	if (handle == NULL || handle == (HANDLE)-1)
		return -1;
	if (!k32_CloseHandle(handle))
		return -1;
	return 0;
}
