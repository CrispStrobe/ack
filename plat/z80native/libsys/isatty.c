/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include "libsys.h"

int isatty(int fd)
{
	/* Port latches have no terminal discipline or terminal mode service. */
	errno = _sys_validfd(fd) ? ENOTTY : EBADF;
	return 0;
}
