/* Test the real linker twice with identical input. Select its file-backed
 * strategy without exhausting the host or adding a production option. */
#define main led_main
#include "main.c"
#undef main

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
