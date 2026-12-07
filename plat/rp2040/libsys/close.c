#include <errno.h>
#include <unistd.h>

/* The platform owns three fixed console descriptors and has no filesystem. */
int close(int fd)
{
	if (fd >= 0 && fd <= 2)
		return 0;
	errno = EBADF;
	return -1;
}
