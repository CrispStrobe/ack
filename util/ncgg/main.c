/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include <stdlib.h>
#include <stdio.h>
#include "param.h"
#include "hall.h"
#include "expr.h"
#include "extern.h"

char* filename;

int main(int argc, char** argv)
{
	while (argc > 1 && argv[1][0] == '-')
	{
		switch (argv[1][1])
		{
			case 'c':
				code_in_c = 0;
				break;
			case 'd':
				tabledebug++;
				break;
			case 'v':
				verbose++;
				break;
			case 'o':
				if (argc < 3)
				{
					fprintf(stderr, "-o requires an output directory\n");
					return EXIT_FAILURE;
				}
				outputdir = argv[2];
				argv++;
				argc--;
				break;
			default:
				fprintf(stderr, "Unknown flag -%c\n", argv[1][1]);
				return EXIT_FAILURE;
		}
		argc--;
		argv++;
	}
	if (argc == 2)
	{
		if (freopen(argv[1], "r", stdin) == NULL)
		{
			perror(argv[1]);
			return EXIT_FAILURE;
		}
		filename = argv[1];
	}
	else if (argc == 1)
	{
		filename = "";
	}
	else
	{
		fprintf(stderr, "Usage: ncgg [-c] [-d] [-v] [-o directory] [table]\n");
		return EXIT_FAILURE;
	}
	initemhash();
	enterkeyw();
	initnodes();
	initio();
	yyparse();
	if (nerrors == 0)
	{
		finishio();
		if (verbose)
		{
			statistics();
			hallverbose();
		}
	}
	else
	{
		errorexit();
	}
	exit(nerrors == 0 ? 0 : -1);
}
