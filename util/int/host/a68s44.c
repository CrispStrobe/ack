/* Run the real EM 4/4 Algol 68 compiler image with its ordinary file argv. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "em_path.h"
#include "../host.h"

int main(int argc, char* argv[])
{
	static const char suffix[] = "/lib/ack/em_a68s44.out";
	const char* root = getenv("ACKDIR");
	char* image;
	char** arguments;
	int i;

	if (!root)
		root = EM_DIR;
	image = malloc(strlen(root) + sizeof(suffix));
	arguments = calloc((size_t)argc + 2, sizeof(*arguments));
	if (!image || !arguments)
	{
		fprintf(stderr, "%s: cannot allocate interpreter arguments\n", argv[0]);
		free(image);
		free(arguments);
		return 1;
	}
	strcpy(image, root);
	strcat(image, suffix);
	arguments[0] = argv[0];
	arguments[1] = image;
	for (i = 1; i < argc; i++)
		arguments[i + 1] = argv[i];
	/* em_int_main terminates the process, preserving the compiler exit status. */
	return em_int_main(argc + 1, arguments);
}
