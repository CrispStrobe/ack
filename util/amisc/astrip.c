/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <errno.h>
#include <string.h>
#include <sys/stat.h>
#include "system.h"
#include "object.h"
#include "out.h"

/*

    astrip -- remove symbols and relocation bits

*/

char* tname;
FILE* tf;
struct outhead buf;
int readerror, writeerror;

static int copy(char*, char*, long, FILE*, FILE*);
static int strip(char*);

int main(int argc, char** argv)
{
	int status = 0;

	tname = sys_maketempfile("ack", "dat");
	if (!tname)
	{
		fprintf(stderr, "astrip: cannot create temporary file in %s: %s\n",
			sys_gettmpdir(), strerror(errno));
		return EXIT_FAILURE;
	}
	while (--argc)
	{
		int result = strip(argv[argc]);
		if (result > status)
			status = result;
		if (status > 1)
			break;
	}
	remove(tname);
	free(tname);
	return status;
}

int strip(char* name)
{
	long size;
	FILE* temporary;
	FILE* output;
	int result;

	if (!rd_open(name))
	{
		fprintf(stderr, "astrip: cannot open %s\n", name);
		return (1);
	}
	readerror = 0;
	writeerror = 0;
	rd_ohead(&buf);
	if (readerror || BADMAGIC(buf))
	{
		fprintf(stderr, "astrip: %s-- bad format\n", name);
		rd_close();
		return (1);
	}
	size = OFF_RELO(buf) - SZ_HEAD;
	if (size < 0)
	{
		fprintf(stderr, "astrip: %s-- bad format\n", name);
		rd_close();
		return (1);
	}
	buf.oh_flags &= ~HF_LINK;
	buf.oh_nrelo = 0;
	buf.oh_nname = 0;
	buf.oh_nchar = 0;

	if (!wr_open(tname))
	{
		fprintf(stderr, "astrip: cannot create temp file %s\n", tname);
		rd_close();
		return (2);
	}
	wr_ohead(&buf);
	wr_close();
	if (writeerror)
	{
		fprintf(stderr, "astrip: write error on temp file %s\n", tname);
		rd_close();
		return (1);
	}
	temporary = fopen(tname, "ab+");
	if (!temporary || fseek(temporary, 0, SEEK_END) != 0 || ftell(temporary) != SZ_HEAD)
	{
		fprintf(stderr, "astrip: cannot create temp file %s\n", tname);
		rd_close();
		if (temporary)
			fclose(temporary);
		return (2);
	}
	result = copy(name, tname, size, rd_fd(), temporary);
	rd_close();
	if (result)
	{
		fclose(temporary);
		return (1);
	}
	if (fflush(temporary) != 0 || sys_rewind(temporary) != 0)
	{
		fprintf(stderr, "astrip: cannot finish temp file %s\n", tname);
		fclose(temporary);
		return (1);
	}

	output = fopen(name, "wb");
	if (!output)
	{
		fprintf(stderr, "astrip: cannot write %s\n", name);
		fclose(temporary);
		return (1);
	}
	result = copy(tname, name, size + SZ_HEAD, temporary, output);
	if (fclose(output) != 0)
	{
		if (!result)
			fprintf(stderr, "astrip: write error on %s\n", name);
		result = 1;
	}
	fclose(temporary);
	if (result)
		return (2);
	/* Change the mode to everything. */
	chmod(name, S_IRWXU | S_IRWXG | S_IRWXO);
	return (0);
}

static int copy(char* fnam, char* tnam, long size, FILE* fr, FILE* fw)
{
	int s;
	char lbuf[512];

	while (size > (long)0)
	{
		s = 512;
		if (size < 512)
			s = (int)size;
		rd_bytes(fr, lbuf, (long)s);
		if (readerror)
		{
			fprintf(stderr, "astrip: unexpected eof on %s\n", fnam);
			return (1);
		}
		wr_bytes(fw, lbuf, (long)s);
		if (writeerror)
		{
			fprintf(stderr, "astrip: write error on %s\n", tnam);
			return (1);
		}
		size -= (long)s;
	}
	return (0);
}

void rd_fatal(void)
{
	readerror = 1;
}

void wr_fatal(void)
{
	writeerror = 1;
}
