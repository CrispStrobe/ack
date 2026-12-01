/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include "libsys.h"

/* The BSP owns exactly three console descriptors. Closing one releases that
 * handle; the physical BIOS console remains available to the other handles. */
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
