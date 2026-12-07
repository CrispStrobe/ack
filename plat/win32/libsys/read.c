/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * ReadFile, like write(2): the count it reports is the return value.  The
 * console handle needs no special treatment here; when the standard input is
 * a file or a pipe the handle is that file or pipe.
 */

int read(int fd, void* buffer, size_t count)
{
	HANDLE handle = win32_handle(fd);
	DWORD got = 0;

	if (count == 0)
		return 0;
	if (handle == NULL || handle == (HANDLE)-1)
		return -1;
	if (!k32_ReadFile(handle, buffer, (DWORD)count, &got, NULL))
		return -1;
	return (int)got;
}
