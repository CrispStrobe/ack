/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.

 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#include <stdlib.h>
#include <stdio.h>
#include <stdbool.h>
#include <limits.h>
#include "out.h"
#include "object.h"
#include "obj.h"

extern void rd_fatal(void);

/*
 * Parts of the output file.
 */
#undef PARTEMIT
#undef PARTRELO
#undef PARTNAME
#undef PARTCHAR
#undef PARTDBUG
#undef NPARTS

#define	PARTEMIT	0
#define	PARTRELO	1
#define	PARTNAME	2
#define	PARTCHAR	3
#ifdef SYMDBUG
#define PARTDBUG	4
#else
#define PARTDBUG	3
#endif
#define	NPARTS		(PARTDBUG + 1)

static long		offset[MAXSECT];

static FILE*	outfile;
static long		outseek[NPARTS];
static long		currpos;
static long		rd_base;
#define OUTSECT(i) \
	(outseek[PARTEMIT] = offset[i])
#define BEGINSEEK(p, o) \
	(outseek[(p)] = (o))

static int sectionnr;

static bool
OUTREAD(int p, char* b, long n)
{
	long l = outseek[p];

	if (n < 0 || l < 0 || l > LONG_MAX - n || (currpos != l && fseek(outfile, l, SEEK_SET) != 0)) {
		currpos = -1; /* Force the next read to seek again. */
		rd_fatal();
		return false;
	}
	if (n > 0) {
		long rem = n;
		char *dst = b;

		while (rem > 0) {
			size_t chunk = rem >= INT_MAX ? (size_t)INT_MAX : (size_t)rem;
			if (fread(dst, 1, chunk, outfile) != chunk) {
				currpos = -1;
				rd_fatal();
				return false;
			}
			dst += chunk;
			rem -= (long)chunk;
		}
	}
	l += n;
	currpos = l;
	outseek[p] = l;
	return true;
}

/*
 * Open the output file according to the chosen strategy.
 */
int rd_open(const char* filename)
{

	if ((outfile = fopen(filename, "rb")) == NULL)
		return 0;
	return rd_fdopen(outfile);
}

static int offcnt;

int rd_fdopen(FILE* fd)
{
	int i;

	for (i = 0; i < NPARTS; i++) outseek[i] = 0;
	offcnt = 0;
	rd_base = ftell(fd);
	if (rd_base < 0 || rd_base > LONG_MAX - SZ_HEAD) {
		return 0;
	}
	currpos = rd_base;
	outseek[PARTEMIT] = currpos;
	outfile = fd;
	sectionnr = 0;
	return 1;
}

void rd_close(void)
{

	fclose(outfile);
	outfile = NULL;
}

FILE* rd_fd(void)
{
	return outfile;
}

static void
read_head(struct outhead* head, bool allow_wide)
{
	long off;

	if (!OUTREAD(PARTEMIT, (char *) head, (long) SZ_HEAD)) {
		head->oh_magic = 0;
		return;
	}
	{
		char *c = (char *) head + (SZ_HEAD-4);

		head->oh_nchar = uget4(c);
		c -= 4; head->oh_nemit = uget4(c);
		c -= 2; head->oh_nname = uget2(c);
		c -= 2; head->oh_nrelo = uget2(c);
		c -= 2; head->oh_nsect = uget2(c);
		c -= 2; head->oh_flags = uget2(c);
		c -= 2; head->oh_stamp = uget2(c);
		c -= 2; head->oh_magic = uget2(c);
	}
	if (BADMAGIC(*head))
		return; /* Leave the magic for the caller, without computing seeks. */
	if (head->oh_nsect > MAXSECT) {
		fputs("object has too many sections\n", stderr);
		head->oh_magic = 0;
		rd_fatal();
		return;
	}
	{
		bool wide = HAS_WIDE_MARKER(*head);
		if (wide && !allow_wide) {
			fputs("wide object not supported by this reader\n", stderr);
			head->oh_magic = 0; /* Some rd_fatal callbacks return. */
			rd_fatal();
			return;
		}
		uint64_t end = OBJ_EXTENT(*head);
		if (end > (uint64_t)(LONG_MAX - rd_base) || (wide && end > UINT32_MAX)) {
			fputs(wide ? "wide object exceeds 32-bit or host file offsets\n"
			           : "classic object exceeds host file offsets\n", stderr);
			head->oh_magic = 0;
			rd_fatal();
			return;
		}
	}
	off = OFF_RELO(*head) + rd_base;
	BEGINSEEK(PARTRELO, off);
	off += (long) head->oh_nrelo * SZ_RELO;
	BEGINSEEK(PARTNAME, off);
	off += (long) head->oh_nname * SZ_NAME;
	BEGINSEEK(PARTCHAR, off);
#ifdef SYMDBUG
	off += head->oh_nchar;
	BEGINSEEK(PARTDBUG, off);
#endif
}

void
rd_ohead(struct outhead* head)
{
	read_head(head, false);
}

void
rd_ohead_wide(struct outhead* head)
{
	read_head(head, true);
}

void
rd_rew_relos(struct outhead* head)
{
	long off = OFF_RELO(*head) + rd_base;

	BEGINSEEK(PARTRELO, off);
}

void
rd_sect(struct outsect* sect, unsigned int cnt)
{
	char *c;

	if (cnt > MAXSECT || offcnt < 0 || offcnt > MAXSECT - (int)cnt) {
		rd_fatal();
		return;
	}
	c = (char *) sect + (size_t)cnt * SZ_SECT;
	if (!OUTREAD(PARTEMIT, (char *) sect, (long)cnt * SZ_SECT))
		return;
	sect += cnt;
	offcnt += (int)cnt;
	while (cnt--) {
		sect--;

		c -= 4; sect->os_lign = uget4(c);
		c -= 4; sect->os_flen = uget4(c);
		c -= 4; sect->os_foff = uget4(c);
		c -= 4; sect->os_size = uget4(c);
		c -= 4; sect->os_base = uget4(c);

		if ((uint64_t)sect->os_foff > (uint64_t)(LONG_MAX - rd_base)) {
			offset[--offcnt] = -1;
			rd_fatal();
			return;
		}
		offset[--offcnt] = (long)sect->os_foff + rd_base;
	}
}

void
rd_outsect(int sectno)
{
	if (sectno < 0 || sectno >= MAXSECT) {
		rd_fatal();
		return;
	}
	OUTSECT(sectno);
	sectionnr = sectno;
}

/*
 * We don't have to worry about byte order here.
 */
void
rd_emit(char* emit, long cnt)
{
	if (sectionnr < 0 || sectionnr >= MAXSECT) {
		rd_fatal();
		return;
	}
	if (OUTREAD(PARTEMIT, emit, cnt))
		offset[sectionnr] += cnt;
}

void
rd_relo(struct outrelo* relo, unsigned int cnt)
{

	if (!OUTREAD(PARTRELO, (char *) relo, (long) cnt * SZ_RELO))
		return;
	{
		char *c = (char *) relo + (long) cnt * SZ_RELO;

		relo += cnt;
		while (cnt--) {
			relo--;
			c -= 4; relo->or_addr = uget4(c);
			c -= 2; relo->or_nami = uget2(c);
			c -= 2; relo->or_sect = uget2(c);
			c -= 2; relo->or_type = uget2(c);
		}
	}
}

/* A symbol's name is at an unsigned file offset, or zero for no name.
 * The in-memory union uses long to match the stdio seek interface. */
static long name_offset(const char* c)
{
	uint32_t pos = uget4(c);
#if LONG_MAX < UINT32_MAX
	if (pos > LONG_MAX) {
		fputs("symbol name offset exceeds LONG_MAX\n", stderr);
		rd_fatal();
		return 0; /* Some rd_fatal callbacks return. */
	}
#endif
	return (long)pos;
}

void
rd_name(struct outname* name, unsigned int cnt)
{

	if (!OUTREAD(PARTNAME, (char *) name, (long) cnt * SZ_NAME))
		return;
	{
		char *c = (char *) name + (long) cnt * SZ_NAME;

		name += cnt;
		while (cnt--) {
			name--;
			c -= 4; name->on_valu = uget4(c);
			c -= 2; name->on_desc = uget2(c);
			c -= 2; name->on_type = uget2(c);
			c -= 4; name->on_foff = name_offset(c);
		}
	}
}

void
rd_string(char* addr, long len)
{

	OUTREAD(PARTCHAR, addr, len);
}





#ifdef SYMDBUG
void
rd_dbug(char* buf, long size)
{
	OUTREAD(PARTDBUG, buf, size);
}
#endif
