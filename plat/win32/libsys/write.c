/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * WriteFile reports the number of bytes written, which is what write()
 * returns.  Counts are unsigned, so a partial write is a partial write, not
 * an error.
 */

int write(int fd, const void* buffer, size_t count)
{
	HANDLE handle = win32_handle(fd);
	DWORD written = 0;

	if (handle == NULL || handle == (HANDLE)-1)
		return -1;
	if (!k32_WriteFile(handle, buffer, (DWORD)count, &written, NULL))
		return -1;
	return (int)written;
}
