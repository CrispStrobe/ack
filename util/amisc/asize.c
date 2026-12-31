/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <inttypes.h>
#include "object.h"
#include "out.h"

/*
    asize -- determine object size

*/

int main(int argc, char** argv)
{
	struct outhead buf;
	struct outsect sbuf;
	unsigned short nrsect;
	/* A sum of unsigned 32-bit section sizes must not depend on host long. */
	uint64_t sum;
	int gorp;
	int status = EXIT_SUCCESS;
	char* default_arg = "a.out";
	char** files;

	if (argc <= 1)
	{
		argc = 1;
		files = &default_arg;
	}
	else
	{
		argc--;
		files = argv + 1;
	}
	gorp = argc;

	while (argc--)
	{
		char* file = *files++;
		if (!rd_open(file))
		{
			fprintf(stderr, "asize: cannot open %s\n", file);
			status = EXIT_FAILURE;
			continue;
		}
		rd_ohead(&buf);
		if (BADMAGIC(buf))
		{
			fprintf(stderr, "asize: %s-- bad format\n", file);
			rd_close();
			status = EXIT_FAILURE;
			continue;
		}
		nrsect = buf.oh_nsect;
		if (nrsect == 0)
		{
			fprintf(stderr, "asize: %s-- no sections\n", file);
			rd_close();
			status = EXIT_FAILURE;
			continue;
		}
		if (gorp > 1)
			printf("%s: ", file);

		sum = 0;
		while (nrsect-- > 0)
		{
			rd_sect(&sbuf, 1);
			printf("%lu", (unsigned long)sbuf.os_size);
			sum += sbuf.os_size;
			if (nrsect > 0)
				putchar('+');
		}
		printf(" = %" PRIu64 " = 0x%" PRIx64 "\n", sum, sum);
		rd_close();
	}
	exit(status);
}

void rd_fatal(void)
{
	fprintf(stderr, "read error\n");
	exit(2);
}
