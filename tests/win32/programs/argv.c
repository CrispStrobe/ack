#include <stdio.h>

/* argc and the arguments after the program name, so that the output can be
 * compared with a platform whose argv[0] is a different path. */

int main(int argc, char** argv)
{
	int i;

	printf("argc=%d\n", argc);
	for (i = 1; i < argc; i++)
		printf("arg[%d]=%s\n", i, argv[i]);
	return argc;
}
