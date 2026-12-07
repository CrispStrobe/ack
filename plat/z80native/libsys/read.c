#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include "libsys.h"

ssize_t read(int fd, void* buffer, size_t count)
{
	if (fd != 0 || !_sys_validfd(fd))
	{
		errno = EBADF;
		return -1;
	}
	if (count == 0)
		return 0;
	*(unsigned char*)buffer = _sys_rawread();
	return 1;
}
