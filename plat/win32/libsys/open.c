/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdarg.h>
#include "win32.h"

/*
 * open() and creat() on top of CreateFileA.  This port has no descriptor
 * table: the descriptor *is* the Windows handle, and win32_handle() in
 * handle.c only gives 0, 1 and 2 their standard meaning, so a handle value
 * (a multiple of four, never 0 or 1) can be passed back to read(), write(),
 * lseek() and close() unchanged.
 *
 * The mode argument exists for creat() and O_CREAT; Windows has no file
 * permissions of its own, so it is ignored.
 */

#define CREATE_ALWAYS 2UL
#define OPEN_EXISTING 3UL
#define OPEN_ALWAYS 4UL
#define TRUNCATE_EXISTING 5UL

int open(const char* path, int access, ...)
{
	DWORD desired;
	DWORD disposition;
	HANDLE handle;
	int accmode;

	if (path == NULL)
		return -1;

	accmode = access & O_ACCMODE;
	desired = 0;
	if (accmode == O_RDONLY || accmode == O_RDWR)
		desired |= WIN32_GENERIC_READ;
	if (accmode == O_WRONLY || accmode == O_RDWR)
		desired |= WIN32_GENERIC_WRITE;
	if (desired == 0 && accmode != O_RDONLY)
		return -1;

	if (access & O_CREAT)
		disposition = (access & O_TRUNC) ? CREATE_ALWAYS : OPEN_ALWAYS;
	else if (access & O_TRUNC)
		disposition = TRUNCATE_EXISTING;
	else
		disposition = OPEN_EXISTING;

	handle = k32_CreateFileA(path, desired, WIN32_FILE_SHARE_ALL, NULL, disposition,
	    WIN32_FILE_ATTRIBUTE_NORMAL, NULL);
	if (handle == (HANDLE)-1)
		return -1;

	if ((access & O_APPEND) && k32_SetFilePointer(handle, 0, NULL, 2) == -1)
	{
		k32_CloseHandle(handle);
		return -1;
	}

	return (int)handle;
}

int creat(const char* path, mode_t mode)
{
	(void)mode;
	return open(path, O_WRONLY | O_CREAT | O_TRUNC, mode);
}
