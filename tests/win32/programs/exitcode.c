#include <stdio.h>
#include <stdlib.h>

/* The exit status, both by returning from main and by calling exit(). */

int main(int argc, char** argv)
{
	if (argc > 1)
	{
		printf("exiting with %d\n", atoi(argv[1]));
		exit(atoi(argv[1]));
	}
	fprintf(stderr, "a line on the standard error\n");
	printf("exiting with 0 from main\n");
	return 0;
}
