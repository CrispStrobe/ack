#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include "libsys.h"

/* Three standard handles refer to the hardware ports. Closing a handle does
 * not remove the latch, but it does retire that descriptor for this image. */
static unsigned int console_descriptors = 7;

int _sys_validfd(int fd)
{
	return fd >= 0 && fd <= 2 && (console_descriptors & (1U << fd));
}

int close(int fd)
{
	if (!_sys_validfd(fd)) {
		errno = EBADF;
		return -1;
	}
	console_descriptors &= ~(1U << fd);
	return 0;
}
