#include <stdlib.h>
#include <errno.h>
#include <unistd.h>

/* Only the console descriptors exist; closing one succeeds. Pascal closes
 * OUTPUT at exit and reports a failed close as a runtime error. */

int close(int fd)
{
	if ((fd >= 0) && (fd <= 2))
		return 0;
	errno = EBADF;
	return -1;
}
