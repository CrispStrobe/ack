/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <ctype.h>

#ifndef NORCSID
static char rcs_id[] = "$Id$";
#endif

char* fname = 0;
const char* base_dir = "";

FILE* intab;
FILE* dmach;

int offset;

void start(const char*);
void stop(int);
void readm(void);

int main(int argc, char** argv)
{
	int i;

	if (argc < 2)
	{
		fprintf(stderr, "Usage: %s dir [machine ...]\n", argc > 0 && argv[0] ? argv[0] : "mktables");
		return 1;
	}
	start(argv[1]);
	for (i = 2; i < argc; i++)
	{
		fname = argv[i];
		readm();
	}
	stop(argc > 2);
	return 0;
}

void start(const char* dir)
{
	base_dir = dir;
	offset = 0;
	intab = fopen("intable.c", "w");
	dmach = fopen("dmach.c", "w");
	if (intab == NULL || dmach == NULL)
	{
		fprintf(stderr, "Couldn't create output file(s)\n");
		exit(1);
	}
	fprintf(dmach, "#include \"dmach.h\"\n\ndmach\tmassoc[] = {\n");
	fprintf(intab, "char intable[] = {\n");
}

void stop(int filled)
{
	fprintf(dmach, "\t{\"\",\t-1\t}\n} ;\n");
	if (!filled)
		fprintf(intab, "\t0\n");
	fprintf(intab, "\n} ;\n");
	if (ferror(dmach) || fclose(dmach) != 0 || ferror(intab) || fclose(intab) != 0)
	{
		fprintf(stderr, "Error writing output file(s)\n");
		exit(1);
	}
}

static FILE* open_joined(const char* a, const char* b, const char* c)
{
	size_t len = strlen(base_dir) + 1 + strlen(a) + strlen(b) + strlen(c) + 1;
	char* path = malloc(len);
	FILE* fd;

	if (!path)
	{
		fprintf(stderr, "Out of memory\n");
		exit(1);
	}
	if (*base_dir)
		snprintf(path, len, "%s/%s%s%s", base_dir, a, b, c);
	else
		snprintf(path, len, "%s%s%s", a, b, c);
	fd = fopen(path, "r");
	free(path);
	return fd;
}

FILE* do_open(const char* file)
{
	FILE* fd;

	if ((fd = open_joined(file, "/", "descr")) != NULL)
		return fd;
	return open_joined("descr/", file, "");
}

void readm(void)
{
	int i;
	int token;
	FILE* in;

	in = do_open(fname);
	if (in == NULL)
	{
		fprintf(stderr, "Cannot open %s\n", fname);
		return;
	}
	i = 0;
	fprintf(dmach, "\t{\"%s\",\t%d\t},\n", fname, offset);
	fprintf(intab, "\n/* %s */\n\t", fname);
	for (;;)
	{
		token = getc(in);
		offset++;
		if (++i == 10)
		{
			fprintf(intab, "\n\t");
			i = 0;
		}
		else
		{
			fprintf(intab, " ");
		}
		if (token < 0 || token > 127 || !(isprint(token) || isspace(token)))
		{
			if (token != EOF)
			{
				fprintf(stderr, "warning: non-ascii in %s\n", fname);
				fprintf(intab, "%4d", token);
			}
			else
			{
				fprintf(intab, "  0,");
				break;
			}
		}
		else if (isprint(token))
		{
			switch (token)
			{
				case '\'':
					fprintf(intab, "'\\''");
					break;
				case '\\':
					fprintf(intab, "'\\\\'");
					break;
				default:
					fprintf(intab, " '%c'", token);
					break;
			}
		}
		else
			switch (token)
			{
				case '\n':
					fprintf(intab, "'\\n'");
					break;
				case '\t':
					fprintf(intab, "'\\t'");
					break;
				case '\r':
					fprintf(intab, "'\\r'");
					break;
				case '\f':
					fprintf(intab, "'\\f'");
					break;
				case ' ':
					fprintf(intab, " ' '");
					break;
				default:
					fprintf(stderr, "warning: unrec. %d\n", token);
					fprintf(intab, "%4d", token);
					break;
			}
		fprintf(intab, ",");
	}
	fclose(in);
}
