/* Test the real linker twice with identical input. Select its file-backed
 * strategy without exhausting the host or adding a production option. */
#include <errno.h>

#define main led_main
#include "main.c"
#undef main

/* The host suite compiles linker calls with this replacement. */
#undef fseek

int led_test_fseek(FILE* stream, long offset, int whence)
{
	const char* fail_offset = getenv("ACK_TEST_FAIL_SEEK");
	if (fail_offset && whence == SEEK_SET && offset == strtol(fail_offset, NULL, 10))
	{
		errno = EIO;
		return -1;
	}
	return fseek(stream, offset, whence);
}

int main(int argc, char** argv)
{
	if (argc > 1 && strcmp(argv[1], "--stream") == 0)
	{
		incore = false;
		argv[1] = argv[0];
		argv++;
		argc--;
	}
	return led_main(argc, argv);
}
