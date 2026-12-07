/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <unistd.h>
#include "win32.h"

/*
 * stdio needs lseek() to link (flushbuf tells a stream's position and moves
 * it), even though a console program never seeks.  SetFilePointer is the
 * same operation for a handle; on a console or a pipe it fails, which is
 * what lseek(2) does there too.
 *
 * The high half of the file offset is passed as NULL, so offsets are limited
 * to 2 GiB, like off_t here.
 */

long lseek(int fd, long offset, int whence)
{
	HANDLE handle = win32_handle(fd);
	DWORD method;
	long result;

	switch (whence)
	{
		case 0: /* SEEK_SET */
			method = 0; /* FILE_BEGIN */
			break;
		case 1: /* SEEK_CUR */
			method = 1; /* FILE_CURRENT */
			break;
		case 2: /* SEEK_END */
			method = 2; /* FILE_END */
			break;
		default:
			return -1;
	}

	if (handle == NULL || handle == (HANDLE)-1)
		return -1;

	result = (long)k32_SetFilePointer(handle, offset, NULL, method);
	if ((DWORD)result == 0xFFFFFFFFUL)
		return -1;
	return result;
}
