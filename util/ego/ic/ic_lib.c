/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*  I N T E R M E D I A T E   C O D E
 *
 *  I C _ L I B . C
 */

#include <stdio.h>
#include <limits.h>
#include <stdint.h>
#include <em_spec.h>
#include <em_pseu.h>
#include <em_mes.h>
#include <arch.h>
#include "ego/share/types.h"
#include "ego/share/debug.h"
#include "ic.h"
#include "ic_lookup.h"
#include "ic_io.h"
#include "ego/share/global.h"
#include "ego/share/files.h"
#include "ic_lib.h"

static void skip_string(offset n)
{
	/* Read a string of length n and void it */

	if (n < 0)
		error("negative string length in archive message");
	while (n--)
	{
		readchar();
	}
}

static void skip_arguments(void)
{
	/* Skip the arguments of a MES pseudo. The argument
	 * list is terminated by a sp_cend byte.
	 */

	for (;;)
	{
		switch (table2())
		{
			case sp_scon:
				skip_string(get_off());
				break;
			case sp_icon:
			case sp_ucon:
			case sp_fcon:
				get_int(); /* void */
				skip_string(get_off());
				break;
			case sp_cend:
				return;
			case EOF:
				error("unterminated archive message");
			default:
				break;
		}
	}
}

static bool proc_wanted(const char* name)
{
	/* See if 'name' is the name of an external procedure
	 * that has been used before, but for which no body
	 * has been given so far.
	 */

	proc_p p;

	if ((p = proclookup(name, IMPORTING)) != (proc_p)0 && !(p->p_flags1 & PF_BODYSEEN))
	{
		return true;
	}
	else
	{
		return false;
	}
}

static bool data_wanted(const char* name)
{
	/* See if 'name' is the name of an externally visible
	 * data block that has been used before, but for which
	 * no defining occurrence has been given yet.
	 */

	dblock_p db;

	if ((db = symlookup(name, IMPORTING)) != (dblock_p)0 && db->d_pseudo == DUNKNOWN)
	{
		return true;
	}
	else
	{
		return false;
	}
}

static bool wanted_names(void)
{
	/* Read the names of procedures and data labels,
	 * appearing in a 'MES ms_ext' pseudo. Those are
	 * the names of entities that are imported by
	 * a library module.
	 * If any of them is wanted, return true.
	 * A name is wanted if it is the name of a procedure
	 * or data block for which applied occurrences but
	 * no defining occurrence has been met.
	 */

	for (;;)
	{
		switch (table2())
		{
			case DLBX:
				if (data_wanted(string))
				{
					return true;
				}
				/* A data entity with the name
				 * string is available.
				 */
				break;
			case sp_pnam:
				if (proc_wanted(string))
				{
					return true;
				}
				break;
			case sp_cend:
				return false;
			default:
				error("wrong argument of MES %d", ms_ext);
		}
	}
}

static FILE* curfile = NULL;
static bool useful(void)
{
	/* Determine if any entity imported by the current
	 * compact EM assembly file  (which will usually be
	 * part of an archive file) is useful to us.
	 * The file must contain (before any other non-MES line)
	 * a 'MES ms_ext' pseudo that has as arguments the names
	 * of the entities imported.
	 */

	for (;;)
	{
		if (table1() != PSEU || tabval != ps_mes)
		{
			error("cannot find MES %d in library file", ms_ext);
		}
		if (table2() != CSTX1)
		{
			error("message number expected");
		}
		if (tabval == ms_ext)
		{
			/* This is the one we searched */
			return wanted_names();
			/* Read the names of the imported entities
			 * and check if any of them is wanted.
			 */
		}
		else
		{
			skip_arguments(); /* skip remainder of this MES */
		}
	}
}

static bool is_archive(char* name)
{
	/* See if 'name' is the name of an archive file, i.e. it
	 * should end on ".ma" and should at least be four characters
	 * long (i.e. the name ".ma" is not accepted as an archive name!).
	 */

	char* p;

	for (p = name; *p; p++)
		;
	return (p - name > 3) && (*--p == 'a') && (*--p == 'm') && (*--p == '.');
}

static struct ar_hdr hdr;
static long archive_end;

static long archive_position(void)
{
	long pos = ftell(curfile);

	if (pos < 0)
		error("cannot determine archive position");
	return pos;
}

static void archive_seek(long pos)
{
	if (fseek(curfile, pos, SEEK_SET) != 0)
		error("cannot seek in archive");
}

static long archive_long(const char* c)
{
	/* Archive longs put the high 16-bit word first. Decode the signed
	 * disk field without shifting into a signed host long's sign bit or
	 * converting an out-of-range unsigned value to a signed type. */
	uint32_t value = ((uint32_t)(unsigned char)c[0] << 16)
	    | ((uint32_t)(unsigned char)c[1] << 24)
	    | (uint32_t)(unsigned char)c[2]
	    | ((uint32_t)(unsigned char)c[3] << 8);

	return value <= INT32_MAX ? (long)value : -1L - (long)(UINT32_MAX - value);
}

static long member_end(long start)
{
	long end;

	if (hdr.ar_size > LONG_MAX - start)
		error("archive member exceeds host file offsets");
	end = start + hdr.ar_size;
	if (end > archive_end)
		error("truncated archive member");
	return end;
}

static bool read_hdr(void)
{
	/* Read the header of an archive module */

	char buf[AR_TOTAL];
	char* c = buf;
	char* p = hdr.ar_name;
	int i;
	size_t count;

	count = fread(c, 1, AR_TOTAL, curfile);
	if (count != AR_TOTAL)
	{
		if (ferror(curfile))
			error("cannot read archive header");
		if (count != 0)
			error("truncated archive header");
		return false;
	}
	i = 14;
	while (i--)
	{
		*p++ = *c++;
	}

#define get2(c) (((c)[0] & 0377) | ((unsigned)((c)[1] & 0377) << 8))

	hdr.ar_date = archive_long(c);
	c += 4;
	hdr.ar_uid = *c++;
	hdr.ar_gid = *c++;
	hdr.ar_mode = get2(c);
	c += 2;
	hdr.ar_size = archive_long(c);
	if (hdr.ar_size < 0)
		error("negative archive member size");

	return 1;
}

static int argcnt = 0;
static short arstate = NO_ARCHIVE;

FILE* next_file(int argc, char* argv[])
{
	/* See if there are more EM input files. The file names
	 * are given via argv. If a file is an archive file
	 * it is supposed to be a library of EM compact assembly
	 * files. A module (file) contained in this archive file
	 * is only used if it imports at least one procedure or
	 * datalabel for which we have not yet seen a defining
	 * occurrence, although we have seen a used occurrence.
	 */

	long ptr, end;

	for (;;)
	{
		/* This loop is only exited via a return */
		if (arstate == ARCHIVE)
		{
			/* We were reading an archive file */
			ptr = archive_position();
			if (ptr == archive_end)
			{
				/* The final odd member may omit its padding byte. */
				arstate = NO_ARCHIVE;
				continue;
			}
			if (ptr > archive_end)
				error("archive position exceeds file size");
			if (ptr & 1)
			{
				/* modules in an archive file always
				 * begin on a word boundary, i.e. at
				 * an even address.
				 */
				/* ptr < archive_end <= LONG_MAX makes the pad safe. */
				archive_seek(ptr + 1);
			}
			if (read_hdr())
			{ /* read header of next module */
				ptr = archive_position(); /* file position */
				end = member_end(ptr);
				file_init(curfile, ARCHIVE, hdr.ar_size);
				/* tell i/o package that we're reading
				 * an archive module of given length.
				 */
				if (useful())
				{
					/* re-initialize file, because 'useful'
					 * has read some bytes too.
					 */
					archive_seek(ptr); /* start module */
					file_init(curfile, ARCHIVE, hdr.ar_size);
					return curfile;
				}
				else
				{
					/* skip this module */
					archive_seek(end);
				}
			}
			else
			{
				/* done with this archive */
				arstate = NO_ARCHIVE;
			}
		}
		else
		{
			/* open next file, close old */
			if (curfile != NULL)
			{
				fclose(curfile);
			}
			argcnt++;
			if (argcnt >= argc)
			{
				/* done with all arguments */
				return NULL;
			}
			filename = argv[argcnt];
			if ((curfile = fopen(filename, "rb")) == NULL)
			{
				error("cannot open %s", filename);
			}
			if (is_archive(filename))
			{
				/* ends on '.ma' */
				arstate = ARCHIVE;
				arch_init(curfile); /* read magic ar number */
				ptr = archive_position();
				if (fseek(curfile, 0L, SEEK_END) != 0)
					error("cannot determine archive size");
				archive_end = archive_position();
				archive_seek(ptr);
			}
			else
			{
				file_init(curfile, NO_ARCHIVE, 0L);
				return curfile;
			}
		}
	}
}
