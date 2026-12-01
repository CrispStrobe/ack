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
    if (_sys_validfd(fd)) return 1;
    errno = EBADF;
    return 0;
}
