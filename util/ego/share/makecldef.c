/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

/*  MAKECLASSDEF
 *
 * This program is used by several phases of the optimizer
 * to make the file classdefs.h. It reads two files:
 *  - the em_mnem,h file, containing the definitions of the
 *    EM mnemonics
 *  - the class-file, containing tuples:
 *    (mnemonic, src_class, res_class)
 *    where src_class and res_class are integers telling how
 *    to compute the number of bytes popped and pushed
 *    by the instruction.
 * The output (standard output) is a C array.
 */

void error(const char* s)
{
	fprintf(stderr, "%s\n", s);
	exit(-1);
}

void convert(FILE* mnemfile, FILE* classfile)
{
	char mnem1[10], mnem2[10], def[10];
	int src, res, opc;
	int fields;
	bool read_next = true, have_class = false;

	printf("struct class classtab[] = {\n");
	printf("\t{ NOCLASS,\tNOCLASS },\n");
	/* EM mnemonics start at 1, arrays in C at 0 */
	for (;;)
	{
		if (read_next)
		{
			/* read a line like "op_loc 8 1" */
			fields = fscanf(classfile, "%9s%d%d", mnem2, &src, &res);
			have_class = fields == 3;
			if (!have_class && (fields != EOF || ferror(classfile)))
				error("bad class file entry");
		}
		fields = fscanf(mnemfile, "%9s%9s%d", def, mnem1, &opc);
		if (fields == EOF && !ferror(mnemfile))
			break;
		if (fields != 3)
			error("bad mnemonic file entry");
		/* read a line like "#define op_aar 1" */
		if (strcmp(def, "#define") != 0)
		{
			error("bad mnemonic file, #define expected");
		}
		if (!have_class || strcmp(mnem1, mnem2) != 0)
		{
			/* there is no line for this mnemonic, so
			 * it has no class.
			 */
			printf("\t{ NOCLASS,\tNOCLASS },\n");
			read_next = false;
		}
		else
		{
			printf("\t{ CLASS%d,\tCLASS%d },\n", src, res);
			/* print a line like "{ CLASS8, CLASS1 }," */
			read_next = true;
		}
	}
	/* A pending or extra entry would silently hide later mappings. */
	if (have_class)
		error("unmatched class file entry");
	printf("};\n");
}

int main(int argc, char* argv[])
{
	FILE *f1, *f2;

	if (argc != 3)
	{
		error("usage: makeclassdef mnemfile classfile");
	}
	if ((f1 = fopen(argv[1], "rb")) == NULL)
	{
		error("cannot open mnemonic file");
	}
	if ((f2 = fopen(argv[2], "rb")) == NULL)
	{
		error("cannot open class file");
	}
	convert(f1, f2);
	exit(0);
}
