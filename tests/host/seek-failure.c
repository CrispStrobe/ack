/* Compile the host utility with seek-failure.h to inject one failed seek. */
#include "seek-failure.h"
#undef fseek

#include <errno.h>
#include <stdlib.h>

int test_fseek(FILE* stream, long offset, int whence)
{
	static int failed;
	const char* fail_offset = getenv("ACK_TEST_FAIL_SEEK");

	if (!failed && fail_offset && whence == SEEK_SET && offset == strtol(fail_offset, NULL, 10))
	{
		failed = 1;
		errno = EIO;
		return -1;
	}
	return fseek(stream, offset, whence);
}
