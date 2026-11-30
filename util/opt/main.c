/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 * Author: Hans van Staveren
 */
#include <stdlib.h>
#include <stdio.h>
#include <errno.h>
#include <string.h>
#include "param.h"
#include "types.h"
#include "tes.h"
#include "alloc.h"
#include "system.h"
#include <em_spec.h>
#include "ext.h"
#include "util.h"
#include "getline.h"
#include "putline.h"

/* Other external definitions */
extern void cleanup(void);

void flags(char *s)
{
	for (s++; *s; s++)
		switch (*s)
		{
			case 'L':
				Lflag = true;
				break;
			case 'n':
				nflag = true;
				break;
			case 'm':
				if (*(s + 1) == 'l')
				{
					s++;
					repl_longmuls = true;
				}
				repl_muls = atoi(s + 1);
				break;
		}
}

void fileinit(void)
{
	if (readshort() != (short) sp_magic)
		error("wrong input file");
	/* Both routes emit compact EM on stdout. With -L, cleanup() first
	 * adds the library message and then copies the binary temporary file;
	 * its stdout must not translate LF bytes to CRLF on Windows either. */
	sys_setbinarymode(stdout);
	if (Lflag)
	{
		tempname = sys_maketempfile("opt", "dat");
		if (!tempname)
		{
			fprintf(stderr, "%s: cannot create temporary file in %s: %s\n",
				progname, sys_gettmpdir(), strerror(errno));
			exit(EXIT_FAILURE);
		}
		outfile = fopen(tempname, "wb");
		if (outfile == NULL)
		{
			int saved_errno = errno;
			remove(tempname);
			fprintf(stderr, "%s: cannot open temporary file %s: %s\n",
				progname, tempname, strerror(saved_errno));
			exit(EXIT_FAILURE);
		}
	}
	else
	{
		outfile = stdout;
		outshort(sp_magic);
	}
}


/*
 * Main program for EM optimizer
 */

int main(int argc, char* argv[])
{
#ifndef USEMALLOC
	int somespace[STACKROOM];
#endif

	progname = argv[0];
	while (argc-- > 1 && **++argv == '-')
		flags(*argv);
	if (argc > 1)
	{
		fprintf(stderr, "Usage: %s [-Ln] [-m<num>] [name]\n", progname);
		exit(EXIT_FAILURE);
	}
	if (argc)
	{
		if (freopen(*argv, "rb", stdin) == NULL)
			error("Cannot open %s", *argv);
	}
	else
		sys_setbinarymode(stdin);

	fileinit();
#ifdef USEMALLOC
	coreinit();
#else
	coreinit((short *) somespace, (short *) (somespace + STACKROOM));
#endif
	getlines();
	cleanup();
	return (EXIT_SUCCESS);
}

