/* Run a real EM Algol 68 compiler image with its ordinary file argv. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include "em_path.h"
#include "host.h"

#ifndef ACK_A68_MODEL
#define ACK_A68_MODEL 44
#endif
#define MODEL_STRING_INNER(value) #value
#define MODEL_STRING(value) MODEL_STRING_INNER(value)

int main(int argc, char* argv[])
{
	static const char suffix[] = "/lib/ack/em_a68s" MODEL_STRING(ACK_A68_MODEL) ".out";
	const char* root = getenv("ACKDIR");
	char* image;
	char** arguments;
	FILE* initialization;
	int i;

	if (argc != 6)
	{
		fprintf(stderr, "usage: %s source output listing initialization-image scratch\n", argv[0]);
		return 1;
	}
	initialization = fopen(argv[4], "rb");
	if (!initialization)
	{
		fprintf(stderr, "%s: cannot read Algol 68 initialization image '%s': %s\n",
		    argv[0], argv[4], strerror(errno));
		return 1;
	}
	fclose(initialization);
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
