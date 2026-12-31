/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */
/*
**	print symbol tables for
**	ACK object files
**
**	anm [-gopruns] [name ...]
*/

#include <limits.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

#include "object.h"
#include "out.h"
#include "arch.h"
#include "ranlib.h"

int numsort_flg;
int sectsort_flg;
int undef_flg;
int revsort_flg = 1;
int globl_flg;
int nosort_flg;
int arch_flg;
int prep_flg;
int read_error;
struct outhead hbuf;
char* filename;
int narg;

static bool process(FILE*);
static void do_file(FILE*);
static int compare(const void* p1, const void* p2);
void rd_fatal(void);

int main(int argc, char** argv)
{
	int status = EXIT_SUCCESS;

	if (--argc > 0 && argv[1][0] == '-' && argv[1][1] != 0)
	{
		argv++;
		while (*++*argv)
			switch (**argv)
			{
				case 'n': /* sort numerically */
					numsort_flg++;
					continue;

				case 's': /* sort in section order */
					sectsort_flg++;
					continue;

				case 'g': /* globl symbols only */
					globl_flg++;
					continue;

				case 'u': /* undefined symbols only */
					undef_flg++;
					continue;

				case 'r': /* sort in reverse order */
					revsort_flg = -1;
					continue;

				case 'p': /* don't sort -- symbol table order */
					nosort_flg++;
					continue;

				case 'o': /* prepend a name to each line */
					prep_flg++;
					continue;

				default: /* oops */
					fprintf(stderr, "anm: invalid argument -%c\n", *argv[0]);
					exit(1);
			}
		argc--;
	}
	if (argc == 0)
	{
		argc = 1;
		argv[1] = "a.out";
	}
	narg = argc;

	while (argc--)
	{
		FILE* fd;

		filename = *++argv;
		if ((fd = fopen(filename, "rb")) == NULL)
		{
			fprintf(stderr, "anm: cannot open %s\n", filename);
			status = EXIT_FAILURE;
			continue;
		}
		if (!process(fd))
			status = EXIT_FAILURE;
		fclose(fd);
	}
	return status;
}

static bool process(FILE* fd)
{
	unsigned int magic;
	struct ar_hdr archive_header;
	static char buf[sizeof(archive_header.ar_name) + 1];

	read_error = 0;
	if (narg > 1)
		printf("\n%s:\n", filename);

	magic = rd_unsigned2(fd);
	if (read_error)
		return false;
	switch (magic)
	{
		case O_MAGIC:
			if (fseek(fd, 0L, SEEK_SET) != 0)
			{
				fprintf(stderr, "anm: cannot rewind %s\n", filename);
				return false;
			}
			do_file(fd);
			break;
		case ARMAG:
		case AALMAG:
			while (rd_arhdr(fd, &archive_header))
			{
				/* The padding byte also has to fit in the host seek range. */
				long start = ftell(fd);
				long size = archive_header.ar_size;
				if (start < 0 || size < 0 || size > LONG_MAX - start - (size & 1))
				{
					fprintf(stderr, "anm: archive member outside host file offsets\n");
					exit(EXIT_FAILURE);
				}
				long nextpos = start + size + (size & 1);
				memcpy(buf, archive_header.ar_name, sizeof(archive_header.ar_name));
				buf[sizeof(archive_header.ar_name)] = '\0';
				filename = buf;
				if (strcmp(filename, SYMDEF))
				{
					printf("\n%s:\n", filename);
					do_file(fd);
				}
				if (fseek(fd, nextpos, SEEK_SET) != 0)
				{
					fprintf(stderr, "anm: cannot seek to next archive member\n");
					exit(EXIT_FAILURE);
				}
			}
			break;
		default:
			fprintf(stderr, "anm: %s -- bad format\n", filename);
			return false;
	}
	return read_error == 0;
}

static void do_file(FILE* fd)
{
	struct outname* nbufp = NULL;
	struct outname nbuf;
	char* cbufp;
	long charoff;
	uint32_t s_base[MAXSECT];
	long n;
	unsigned readcount;
	int i, j;

	read_error = 0;
	if (!rd_fdopen(fd))
	{
		rd_fatal();
		return;
	}

	rd_ohead(&hbuf);
	if (read_error)
	{
		return;
	}
	if (BADMAGIC(hbuf))
	{
		return;
	}

	n = hbuf.oh_nname;
	if (n == 0)
	{
		fprintf(stderr, "anm: %s -- no name list\n", filename);
		return;
	}

	if (hbuf.oh_nchar == 0)
	{
		fprintf(stderr, "anm: %s -- no names\n", filename);
		return;
	}
	if ((readcount = hbuf.oh_nchar) != hbuf.oh_nchar)
	{
		fprintf(stderr, "anm: string area too big in %s\n", filename);
		exit(2);
	}

	/* Each 8086 section has its own encoded base. */
	if (hbuf.oh_flags & HF_8086)
	{
		if (hbuf.oh_nsect > MAXSECT)
		{
			fprintf(stderr, "anm: too many sections in %s\n", filename);
			return;
		}
		for (i = 0; i < hbuf.oh_nsect; i++)
		{
			struct outsect section;
			rd_sect(&section, 1);
			if (read_error)
				return;
			s_base[i] = (section.os_base >> 12) & 03777760;
		}
	}

	if ((cbufp = (char*)malloc(readcount)) == NULL)
	{
		fprintf(stderr, "anm: out of memory on %s\n", filename);
		exit(2);
	}
	rd_string(cbufp, hbuf.oh_nchar);
	if (read_error)
	{
		free(cbufp);
		return;
	}

	charoff = OFF_CHAR(hbuf);
	i = 0;
	while (--n >= 0)
	{
		rd_name(&nbuf, 1);
		if (read_error)
		{
			break;
		}

		if (globl_flg && (nbuf.on_type & S_EXT) == 0)
			continue;

		if (undef_flg && ((nbuf.on_type & S_TYP) != S_UND || (nbuf.on_type & S_ETC) != 0))
			continue;

		if (nbuf.on_foff == 0)
			nbuf.on_mptr = 0;
		else
		{
			/* Subtract file offsets before adding to the string pointer.
			 * On LLP64 a long cannot hold that pointer. */
			long offset = nbuf.on_foff - charoff;
			if (offset < 0 || (unsigned long)offset >= readcount
			    || !memchr(cbufp + offset, 0, readcount - offset))
			{
				fprintf(stderr, "anm: invalid symbol name in %s\n", filename);
				break;
			}
			nbuf.on_mptr = cbufp + offset;
		}

		/* adjust value for specially encoded bases */
		if (hbuf.oh_flags & HF_8086)
		{
			if (((nbuf.on_type & S_ETC) == 0) || ((nbuf.on_type & S_ETC) == S_SCT))
			{
				j = (nbuf.on_type & S_TYP) - S_MIN;
				if (j >= 0 && j < hbuf.oh_nsect)
					nbuf.on_valu += s_base[j];
			}
		}

		if (nbufp == NULL)
			nbufp = (struct outname*)malloc(sizeof(struct outname));
		else
			nbufp = (struct outname*)realloc(nbufp, (i + 1) * sizeof(struct outname));
		if (nbufp == NULL)
		{
			fprintf(stderr, "anm: out of memory on %s\n", filename);
			exit(2);
		}
		nbufp[i++] = nbuf;
	}

	if (nbufp && nosort_flg == 0)
		qsort(nbufp, i, sizeof(struct outname), compare);

	for (n = 0; n < i; n++)
	{
		char cs1[4];
		char cs2[4];

		if (prep_flg)
			printf("%s:", filename);

		switch (nbufp[n].on_type & S_ETC)
		{
			case S_SCT:
				sprintf(cs1, "%2d", (nbufp[n].on_type & S_TYP) - S_MIN);
				sprintf(cs2, " S");
				break;
			case S_FIL:
				sprintf(cs1, " -");
				sprintf(cs2, " F");
				break;
			case S_MOD:
				sprintf(cs1, " -");
				sprintf(cs2, " M");
				break;
			case S_COM:
				sprintf(cs1, " C");
				if (nbufp[n].on_type & S_EXT)
					sprintf(cs2, " E");
				else
					sprintf(cs2, " -");
				break;
			case 0:
				if (nbufp[n].on_type & S_EXT)
					sprintf(cs2, " E");
				else
					sprintf(cs2, " -");

				switch (nbufp[n].on_type & S_TYP)
				{
					case S_UND:
						sprintf(cs1, " U");
						break;
					case S_ABS:
						sprintf(cs1, " A");
						break;
					default:
						sprintf(cs1, "%2d", (nbufp[n].on_type & S_TYP) - S_MIN);
				}
				break;
			default:
				sprintf(cs1, "??");
				sprintf(cs2, " ?");
		}

		printf(
		    "%8lx %s %s %s\n", (unsigned long)nbufp[n].on_valu, cs1, cs2,
		    nbufp[n].on_mptr ? nbufp[n].on_mptr : "(NULL)");
	}

	if (nbufp)
		free((char*)nbufp);
	if (cbufp)
		free((char*)cbufp);
}

static int compare(const void* v1, const void* v2)
{
	const struct outname* p1 = v1;
	const struct outname* p2 = v2;
	int i;

	if (sectsort_flg)
	{
		if ((p1->on_type & S_TYP) > (p2->on_type & S_TYP))
			return (revsort_flg);
		if ((p1->on_type & S_TYP) < (p2->on_type & S_TYP))
			return (-revsort_flg);
	}

	if (numsort_flg)
	{
		if (p1->on_valu > p2->on_valu)
			return (revsort_flg);
		if (p1->on_valu < p2->on_valu)
			return (-revsort_flg);
	}

	if (!p1->on_mptr)
	{
		if (!p2->on_mptr)
			return 0;
		return -revsort_flg;
	}
	if (!p2->on_mptr)
		return revsort_flg;

	i = strcmp(p1->on_mptr, p2->on_mptr);

	if (i > 0)
		return (revsort_flg);
	if (i < 0)
		return (-revsort_flg);

	return (0);
}

void rd_fatal(void)
{
	fprintf(stderr, "read error on %s\n", filename);
	read_error = 1;
}
