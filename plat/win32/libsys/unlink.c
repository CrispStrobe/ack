/* $Source$
 * $State$
 * $Revision$
 */

#include <errno.h>
#include <unistd.h>
#include "win32.h"

enum {
	WIN32_ERROR_FILE_NOT_FOUND = 2,
	WIN32_ERROR_PATH_NOT_FOUND = 3,
	WIN32_ERROR_ACCESS_DENIED = 5,
	WIN32_ERROR_SHARING_VIOLATION = 32,
	WIN32_ERROR_INVALID_NAME = 123
};

int unlink(const char* path)
{
	if (!path)
	{
		errno = EFAULT;
		return -1;
	}
	if (!*path)
	{
		errno = ENOENT;
		return -1;
	}
	if (k32_DeleteFileA(path))
		return 0;

	switch (k32_GetLastError())
	{
		case WIN32_ERROR_FILE_NOT_FOUND:
		case WIN32_ERROR_PATH_NOT_FOUND:
			errno = ENOENT;
			break;
		case WIN32_ERROR_ACCESS_DENIED:
			errno = EACCES;
			break;
		case WIN32_ERROR_SHARING_VIOLATION:
			errno = EBUSY;
			break;
		case WIN32_ERROR_INVALID_NAME:
			errno = EINVAL;
			break;
		default:
			errno = EIO;
			break;
	}
	return -1;
}
