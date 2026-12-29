/* Link only into the monitor test. Never change the host's scheduling. */
#include <errno.h>
#include <stdlib.h>
#include <unistd.h>

int nice(int increment)
{
	if (increment == 1)
	{
		errno = EPERM;
		return -1;
	}
	if (increment == 2)
		return -1; /* A successful result, leaving errno untouched. */
	abort();
}
