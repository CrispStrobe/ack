#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include "libsys.h"

/* stdout and stderr go byte for byte to the port-0 latch, with no
 * newline translation: the latch shows exactly what was written. */

void _sys_write_tty(char c)
{
	_sys_rawwrite(c);
}

ssize_t write(int fd, const void* buffer, size_t count)
{
	const char* p = buffer;
	size_t i;

	if ((fd < 0) || (fd > 2))
	{
		errno = EBADF;
		return -1;
	}

	for (i = 0; i < count; i++)
		_sys_write_tty(*p++);
	return count;
}
