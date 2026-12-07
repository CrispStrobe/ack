/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * stdio asks this to decide whether to line-buffer a stream.  A console
 * handle is a character device; a redirected file or pipe is not.
 */

int isatty(int fd)
{
	HANDLE handle = win32_handle(fd);

	if (handle == NULL || handle == (HANDLE)-1)
		return 0;
	return k32_GetFileType(handle) == WIN32_FILE_TYPE_CHAR;
}
