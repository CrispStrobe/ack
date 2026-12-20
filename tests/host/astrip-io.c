#include "astrip-io.h"
#undef fopen
#undef fflush
#undef fclose

#include <errno.h>
#include <stdlib.h>
#include <string.h>

static FILE* staging;
static FILE* output;

static int fail(const char* operation)
{
	const char* value = getenv("ACK_TEST_ASTRIP_FAILURE");
	if (!value || strcmp(value, operation))
		return 0;
	errno = EIO;
	return 1;
}

FILE* test_astrip_fopen(const char* path, const char* mode)
{
	if (!strcmp(mode, "ab") || !strcmp(mode, "ab+"))
	{
		if (fail("open"))
			return NULL;
		staging = fopen(path, mode);
		return staging;
	}
	if (!strcmp(mode, "wb") && !strcmp(path, "input.o"))
	{
		output = fopen(path, mode);
		return output;
	}
	return fopen(path, mode);
}

int test_astrip_fflush(FILE* stream)
{
	if (stream == staging && fail("flush"))
		return EOF;
	return fflush(stream);
}

int test_astrip_fclose(FILE* stream)
{
	int final = stream == output;
	int result;

	if (stream == staging)
		staging = NULL;
	if (final)
		output = NULL;
	result = fclose(stream);
	return final && fail("close") ? EOF : result;
}
