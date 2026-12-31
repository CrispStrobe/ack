/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <sys/types.h>
#ifdef SYMDBUG
#include <sys/stat.h>
#endif /* SYMDBUG */
#include <fcntl.h>
#include <unistd.h>
#include "arch.h"
#include "out.h"
#include "ranlib.h"
#include "object.h"
#include "const.h"
#include "defs.h"
#include "memory.h"
#include "scan.h"
#include "debug.h"

#define READ 0


FILE* infile; /* Current input stream */
char* archname; /* Name of archive, if reading from archive. */
char* modulname; /* Name of object module. */
int passnumber; /* Current pass */
#ifdef SYMDBUG
long objectsize;
#endif /* SYMDBUG */

static char* modulbase;
static size_t modulsize(struct outhead* head);
static bool all_alloc(void);

static void check_module_header(const struct outhead* head)
{
	if (head->oh_nsect > MAXSECT)
		fatal("object has too many sections");
	if (!HAS_WIDE_MARKER(*head))
	{
		if (wide_objects)
			fatal("--wide requires wide objects");
		return;
	}
	if (head->oh_stamp != O_STAMP_WIDE || !(head->oh_flags & HF_WIDE)
	    || (head->oh_flags & ~(HF_WIDE | HF_LINK)))
		fatal("invalid wide object header");
	if (!wide_objects)
		fatal("wide object requires --wide");
}

/* Check layout before allocating emitted bytes or accumulating 32-bit fields. */
static void prepare_wide_sections(const struct outhead* head, struct outsect* sects)
{
	extern struct outhead outhead;
	extern struct outsect outsect[];
	static unsigned input_names;
	uint64_t total = 0, emit = outhead.oh_nemit, input_emit = OFF_EMIT(*head);
	unsigned nsect = head->oh_nsect > outhead.oh_nsect ? head->oh_nsect : outhead.oh_nsect;

	for (unsigned i = 0; i < nsect; i++)
	{
		uint64_t size = outsect[i].os_size;
		if (i < head->oh_nsect)
		{
			struct outsect* s = &sects[i];
			uint32_t align = s->os_lign > 1 ? s->os_lign : 1;
			if (s->os_flen > s->os_size || s->os_foff > OFF_RELO(*head)
			    || (s->os_flen && s->os_foff != input_emit))
				fatal("invalid wide section file layout");
			input_emit += s->os_flen;
			if (s->os_flen)
				emit += (size - outsect[i].os_flen) + s->os_flen;
			uint64_t rounded = ((uint64_t)s->os_size + align - 1) / align * align;
			size += rounded;
			if (size > UINT32_MAX || size > LONG_MAX)
				fatal("wide section exceeds 32-bit size or host limit");
			s->os_size = (uint32_t)rounded;
		}
		total += size;
	}
	if (OFF_RELO(*head) < 0 || input_emit != (uint64_t)OFF_RELO(*head))
		fatal("invalid wide section file layout");
	if (total > UINT32_MAX)
		fatal("wide image exceeds 32-bit size");
	emit += SZ_HEAD + nsect * SZ_SECT;
	if (emit > UINT32_MAX || emit > LONG_MAX)
		fatal("wide object exceeds 32-bit or host file offsets");
	input_names += head->oh_nname;
	if (input_names + nsect > UINT16_MAX)
		fatal("too many wide object symbols");
}

static void check_wide_names(const struct outhead* head)
{
	const struct outsect* sects = (struct outsect*)modulptr(IND_SECT(*head));
	const struct outname* names = (struct outname*)modulptr(IND_NAME(*head));
	const char* chars = modulptr(IND_CHAR(*head));
	for (unsigned i = 0; i < head->oh_nname; i++)
	{
		const struct outname* name = &names[i];
		int type = name->on_type & S_TYP;
		int section = type - S_MIN;
		if (type == S_CRS || (name->on_type & S_COM))
			fatal("unsupported wide common or cross-reference symbol");
		if ((name->on_type & S_SCT) && section < 0)
			fatal("invalid wide section symbol");
		if (section >= 0 && (section >= head->oh_nsect || name->on_valu > sects[section].os_size))
			fatal("wide symbol outside its section");
		if (name->on_foff)
		{
			uint32_t offset = (uint32_t)name->on_foff - OFF_CHAR(*head);
			if (offset >= head->oh_nchar || !memchr(chars + offset, 0, head->oh_nchar - offset))
				fatal("invalid wide symbol name offset");
		}
		else if (name->on_type & S_EXT)
			fatal("missing wide external symbol name");
	}
}

static unsigned relo_min_width(unsigned type)
{
	switch (type)
	{
		case RELO1:
		case RELO1HI:
		case RELO1HC:
		case RELOAVR8HI:
			return 1;
		case RELO2:
		case RELO2HI:
		case RELO2HISAD:
		case RELO8051A:
		case RELOAVR13:
		case RELOAVR7:
		case RELOAVRLO8:
		case RELOAVRHI8:
		case RELOAVRLO8PM:
		case RELOAVRHI8PM:
		case RELOAVRPM:
			return 2;
		case RELO4:
		case RELOPPC:
		case RELOPPC_LIS:
		case RELOVC4:
		case RELOMIPS:
		case RELOAVRCALL:
		case RELOTHUMBBL:
		case RELOARM:
			return 4;
		case RELO8:
			return 8;
		default:
			return 0;
	}
}

static void check_relocations(const struct outhead* head, const struct outsect* sects,
    const struct outrelo* relo)
{
	for (unsigned i = 0; i < head->oh_nrelo; i++, relo++)
	{
		unsigned type = relo->or_type & RELSZ;
		unsigned width;

		if (wide_objects)
		{
			switch (type)
			{
				case RELO1: width = 1; break;
				case RELO2: width = 2; break;
				case RELO4: width = 4; break;
				case RELO8: width = 8; break;
				default: fatal("unsupported wide relocation type %u", type);
			}
			if (relo->or_type & ~(RELSZ | RELPC | RELBR | RELWR))
				fatal("unsupported wide relocation flags");
		}
		else
		{
			if (type == RELO8)
				fatal("RELO8 requires a wide object");
			width = relo_min_width(type);
			if (width == 0)
				fatal("unsupported relocation type %u", type);
		}
		int section = (int)relo->or_sect - S_MIN;
		if (section < 0 || section >= head->oh_nsect || relo->or_addr > sects[section].os_flen
		    || width > sects[section].os_flen - relo->or_addr)
			fatal(wide_objects ? "wide relocation outside emitted section"
			                   : "relocation outside emitted section");
		if (relo->or_nami > head->oh_nname)
			fatal(wide_objects ? "invalid wide relocation symbol index"
			                   : "invalid relocation symbol index");
	}
}
static bool direct_alloc(struct outhead* head);
static bool indirect_alloc(struct outhead* head);
static bool putemitindex(ind_t sectindex, ind_t emitoff, int allopiece);
static bool putreloindex(ind_t relooff, size_t nrelobytes);
#ifdef SYMDBUG
static bool putdbugindex(ind_t dbugoff, size_t ndbugbytes);
#endif /* SYMDBUG */
static void get_indirect(struct outhead* head, struct outsect* sect);
static void read_modul(void);
static void scan_modul(void);

/*
 * Open the file with name `filename' (if necessary) and examine the first
 * few bytes to see if it's a plain file or an archive.
 * In case of a plain file, the file pointer is repositioned after the
 * examination. Otherwise it is at the beginning of the table of contents.
 */
int getfile(char* filename)
{
	struct ar_hdr archive_header;
	unsigned short magic_number;
#ifdef SYMDBUG
	struct stat statbuf;
#endif /* SYMDBUG */

	archname = (char*)0;
	modulname = (char*)0;

	if (passnumber == FIRST || !incore)
	{
		if ((infile = fopen(filename, "rb")) == NULL)
			fatal("can't read %s", filename);
		magic_number = rd_unsigned2(infile);
	}
	else
	{
		modulbase = modulptr((ind_t)0);
		magic_number = *(unsigned short*)modulbase;
	}

	switch (magic_number)
	{
		case O_MAGIC:
#ifdef SYMDBUG
			if (passnumber == FIRST || !incore)
			{
				if (fstat(infile, &statbuf) < 0)
					fatal("cannot stat %s", filename);
				objectsize = statbuf.st_size;
			}
#endif /* SYMDBUG */
			modulname = filename;
			seek(0);
			return PLAIN;
		case ARMAG:
		case AALMAG:
			archname = filename;
			if (passnumber == FIRST)
			{
				if (!rd_arhdr(infile, &archive_header))
					fatal("%s: unexpected EOF in archive header", filename);
				if (strncmp(archive_header.ar_name, SYMDEF, AR_NAME_MAX) != 0)
					fatal("%s: no table of contents", filename);
			}
			else if (incore)
			{
				modulbase += int_align(sizeof(int));
				core_position += int_align(sizeof(int));
			}
			return ARCHIVE;
		default:
			fatal("%s: wrong magic number", filename);
	}
	UNREACHABLE_CODE;
}

void closefile(char* filename)
{
	if (passnumber == FIRST || !incore)
		fclose(infile);
}

void get_archive_header(struct ar_hdr* archive_header)
{
	if (passnumber == FIRST || !incore)
	{
		if (!rd_arhdr(infile, archive_header))
			fatal("unexpected EOF in archive header");
	}
	else
	{
		/* Copy structs. */
		*archive_header = *(struct ar_hdr*)modulbase;
		modulbase += int_align(sizeof(struct ar_hdr));
		core_position += int_align(sizeof(struct ar_hdr));
	}
#ifdef SYMDBUG
	objectsize = archive_header.ar_size;
#endif /* SYMDBUG */
}

void get_modul(void)
{
	if (passnumber == FIRST)
	{
		rd_fdopen(infile);
		scan_modul();
	}
	else if (!incore)
	{
		rd_fdopen(infile);
		read_modul();
	}
}

/*
 * Read module from the current file. If it doesn't fit into core, the strategy
 * to keep everything in core is abandoned, but we will always put the header,
 * the section table, and the name and string table into core.
 */
static void scan_modul(void)
{
	bool space;
	struct outhead* head;
	struct outsect* sect;

	space = all_alloc();
	if (wide_objects && !space)
		fatal("--wide requires an in-memory link");
	head = (struct outhead*)modulptr(IND_HEAD);
	if (space)
	{
		sect = (struct outsect*)modulptr(IND_SECT(*head));
		get_indirect(head, sect);
	}
	rd_name((struct outname*)modulptr(IND_NAME(*head)), head->oh_nname);
	rd_string((char*)modulptr(IND_CHAR(*head)), head->oh_nchar);
	if (wide_objects)
		check_wide_names(head);
#ifdef SYMDBUG
	if (space)
	{
		get_dbug(*(ind_t*)modulptr(IND_DBUG(*head)), ojectsize - OFF_DBUG(*head));
	}
#endif /* SYMDBUG */
}

/*
 * Allocate space for and read in the header and section table.
 * First get the header. With this we can determine what to allocate
 * for the rest of the module, and with the rest we can determine what
 * to allocate for the section contents.
 * If possible, allocate space for the rest of the module. Return whether
 * this was possible.
 */
static bool all_alloc(void)
{
	struct outhead head;

	if (hard_alloc(ALLOMODL, sizeof(struct outhead)) == BADOFF)
		fatal("no space for module header");
	rd_ohead_wide((struct outhead*)modulptr(IND_HEAD));
	/*
	 * Copy the header because we need it so often.
	 */
	head = *(struct outhead*)modulptr(IND_HEAD);
	check_module_header(&head);
	return direct_alloc(&head) && indirect_alloc(&head);
}

static void prepare_classic_sections(const struct outhead* head, struct outsect* sects)
{
	unsigned short nsect = head->oh_nsect;
	uint64_t relo_off = (uint64_t)OFF_RELO(*head);

	while (nsect--)
	{
		if (sects->os_flen > sects->os_size)
			fatal("section file length exceeds section size");
		if (sects->os_flen > 0
		    && ((uint64_t)sects->os_foff > relo_off
		        || (uint64_t)sects->os_flen > relo_off - sects->os_foff))
			fatal("section file layout out of bounds");
		if (sects->os_lign > 1)
		{
			uint64_t rounded = ((uint64_t)sects->os_size + sects->os_lign - 1)
			    / sects->os_lign * sects->os_lign;
			if (rounded > UINT32_MAX)
				fatal("section size overflow");
			sects->os_size = (uint32_t)rounded;
		}
		sects++;
	}
}

/*
 * Allocate space for the rest of the direct bytes.
 * First allocate the section table and read it in, then allocate the rest
 * and return whether this succeeded.
 */
static bool direct_alloc(struct outhead* head)
{
	ind_t sectindex = IND_SECT(*head);
	struct outsect* sects;
	unsigned short nsect = head->oh_nsect;
	size_t size, rest;

	/*
	 * We already allocated space for the header (IND_SECT bytes, alloc()
	 * rounds), we now need the section, name and string table.
	 */
	size = IND_EMIT(*head) - IND_SECT(*head);
	rest = modulsize(head) - IND_EMIT(*head);
	if (hard_alloc(ALLOMODL, size) == BADOFF)
		fatal("no space for module");
	rd_sect(sects = ((struct outsect*)modulptr(sectindex)), nsect);
	if (wide_objects)
		prepare_wide_sections(head, sects);
	else
		prepare_classic_sections(head, sects);

	return incore && alloc(ALLOMODL, rest) != BADOFF;
}

/*
 * Allocate space for the indirectly accessed pieces: the section contents and
 * the relocation table, and put their indices in the right place.
 */
static bool indirect_alloc(struct outhead* head)
{
	int allopiece;
	unsigned short nsect = head->oh_nsect;
	unsigned short nrelo = head->oh_nrelo;
	ind_t sectindex = IND_SECT(*head);
	ind_t emitoff = IND_EMIT(*head);
	ind_t relooff = IND_RELO(*head);
#ifdef SYMDBUG
	ind_t dbugoff = IND_DBUG(*head);
	size_t dbugsize = objectsize - OFF_DBUG(*head);
#endif /* SYMDBUG */

	assert(incore);
	for (allopiece = ALLOEMIT; allopiece < ALLOEMIT + nsect; allopiece++)
	{
		if (!putemitindex(sectindex, emitoff, allopiece))
			return false;
		sectindex += sizeof(struct outsect);
		emitoff += sizeof(ind_t);
	}
	{
		size_t nrelo_count = nrelo;
		if (nrelo_count > SIZE_MAX / sizeof(struct outrelo))
			return false; /* nrelo * size would overflow */
#ifdef SYMDBUG
		return putreloindex(relooff, nrelo_count * sizeof(struct outrelo)) && putdbugindex(dbugoff, dbugsize);
#else /* SYMDBUG */
		return putreloindex(relooff, nrelo_count * sizeof(struct outrelo));
#endif /* SYMDBUG */
	}
}

/*
 * Allocate space for the contents of the section of which the table entry is
 * at offset `sectindex'. Put the offset of the allocated piece at offset
 * `emitoff'.
 */
static bool putemitindex(ind_t sectindex, ind_t emitoff, int allopiece)
{
	long flen;
	ind_t emitindex;
	static long zeros[MAXSECT];
	long zero = zeros[allopiece - ALLOEMIT];

	/*
	 * Notice that "sectindex" is not a section number!
	 * It contains the offset of the section from the beginning
	 * of the module. Thus, it cannot be used to index "zeros".
	 * AIAIAIAIA
	 */

	flen = ((struct outsect*)modulptr(sectindex))->os_flen;
	if (flen && zero)
	{
		if (zero < 0 || (uint64_t)zero > SIZE_MAX)
			return false;
		if ((emitindex = alloc(allopiece, (size_t)zero)) != BADOFF)
		{
			char* p = address(allopiece, emitindex);

			debug("Zeros %ld\n", zero, 0, 0, 0);
			while (zero--)
				*p++ = 0;
		}
		else
			return false;
		zero = 0;
	}
	zeros[allopiece - ALLOEMIT] = zero + ((struct outsect*)modulptr(sectindex))->os_size - flen;
	if (flen < 0 || (uint64_t)flen > SIZE_MAX)
		return false;
	if ((emitindex = alloc(allopiece, (size_t)flen)) != BADOFF)
	{
		*(ind_t*)modulptr(emitoff) = emitindex;
		return true;
	}
	return false;
}

/*
 * Allocate space for a relocation table with `nrelobytes' bytes, and put the
 * offset at `relooff'.
 */
static bool putreloindex(ind_t relooff, size_t nrelobytes)
{
	ind_t reloindex;

	if ((reloindex = alloc(ALLORELO, nrelobytes)) != BADOFF)
	{
		*(ind_t*)modulptr(relooff) = reloindex;
		return true;
	}
	return false;
}
#ifdef SYMDBUG
/*
 * Allocate space for debugging information and put the offset at `dbugoff'.
 */
static bool putdbugindex(ind_t dbugoff, size_t ndbugbytes)
{
	ind_t dbugindex;

	if ((dbugindex = alloc(ALLODBUG, ndbugbytes)) != BADOFF)
	{
		*(ind_t*)modulptr(dbugoff) = dbugindex;
		return true;
	}
	return false;
}
#endif /* SYMDBUG */

/*
 * Compute addresses and read in. Remember that the contents of the sections
 * and also the relocation table are accessed indirectly.
 */
static void get_indirect(struct outhead* head, struct outsect* sect)
{
	ind_t* emitindex;
	int nsect;
	int piece;
	ind_t* reloindex;

	emitindex = (ind_t*)modulptr(IND_EMIT(*head));
	piece = ALLOEMIT;
	for (nsect = 0; nsect < head->oh_nsect; nsect++)
	{
		rd_outsect(nsect);
		rd_emit(address(piece, *emitindex), sect->os_flen);
		piece++;
		emitindex++;
		sect++;
	}
	reloindex = (ind_t*)modulptr(IND_RELO(*head));
	struct outrelo* relos = (struct outrelo*)address(ALLORELO, *reloindex);
	rd_relo(relos, head->oh_nrelo);
	check_relocations(head, sect - head->oh_nsect, relos);
}

/*
 * Set the file pointer at `pos'.
 */
void seek(long pos)
{
	if ((passnumber == FIRST || !incore) && fseek(infile, pos, SEEK_SET) != 0)
		fatal("cannot seek to offset %ld", pos);
}

/*
 * A file pointer is advanced automatically when reading, a char pointer
 * is not. That's why we do it here. If we don't keep everything in core,
 * we give the space allocated for a module back.
 */
void skip_modul(struct outhead* head)
{
	ind_t skip = modulsize(head);

	if (incore)
	{
		core_position += int_align(skip);
		if (passnumber == SECOND)
			modulbase += int_align(skip);
	}
	else
	{
		dealloc(ALLOMODL);
		core_position = (ind_t)0;
	}
}

/*
 * Read in what we need in pass 2, because we couldn't keep it in core.
 */
static void read_modul(void)
{
	struct outhead* head;
	struct outsect* sects;
	struct outname* names;
	char* chars;
	ind_t sectindex, nameindex, charindex;
	unsigned short nsect, nname;
	size_t size;
	long nchar;

	assert(passnumber == SECOND);
	assert(!incore);
	if (hard_alloc(ALLOMODL, sizeof(struct outhead)) == BADOFF)
		fatal("no space for module header");
	head = (struct outhead*)modulptr(IND_HEAD);
	rd_ohead(head);
	nsect = head->oh_nsect;
	sectindex = IND_SECT(*head);
	nname = head->oh_nname;
	nameindex = IND_NAME(*head);
	nchar = head->oh_nchar;
	charindex = IND_CHAR(*head);
	size = IND_EMIT(*head) - IND_SECT(*head);
	if (hard_alloc(ALLOMODL, size) == BADOFF)
		fatal("no space for module");

	sects = (struct outsect*)modulptr(sectindex);
	names = (struct outname*)modulptr(nameindex);
	chars = modulptr(charindex);

	rd_sect(sects, nsect);
	prepare_classic_sections(head, sects);
	rd_name(names, nname);
	rd_string(chars, nchar);
}

/*
 * Compute how many DIRECT bytes must be allocated for a module of which the
 * header is pointed to by `head':
 *	0. the header,
 * 	1. the section table,
 *	2. the name table,
 *	3. the string table,
 *	4. for each section the offset of its contents,
 *	5. the offset of the relocation table.
#ifdef SYMDBUG
 *	6. the offset of the debugging information.
#endif
 */
static size_t modulsize(struct outhead* head)
{
	/* Each part starts aligned (IND_SECT, IND_NAME, IND_EMIT). */
#ifdef SYMDBUG
	return int_align(IND_DBUG(*head) + sizeof(ind_t));
#else /* SYMDBUG */
	return int_align(IND_RELO(*head) + sizeof(ind_t));
#endif /* SYMDBUG */
}

/* ------------------------------------------------------------------------- */

/*
 * Walk through the relocation table of the current module. We must either walk
 * through core or through file. Startrelo() should be called first.
 */

static struct outrelo* walkrelo;
static unsigned short cnt_relos;
static unsigned short relind;
#define _RELSIZ 64

void startrelo(struct outhead* head)
{
	ind_t reloindex;

	if (incore)
	{
		reloindex = *(ind_t*)(modulbase + IND_RELO(*head));
		walkrelo = (struct outrelo*)address(ALLORELO, reloindex);
	}
	else
	{
		relind = _RELSIZ;
		rd_rew_relos(head);
		cnt_relos = head->oh_nrelo;
	}
}

struct outrelo* nextrelo(void)
{
	static struct outrelo relobuf[_RELSIZ];

	if (incore)
		return walkrelo++;

	if (relind == _RELSIZ)
	{
		unsigned int i = cnt_relos >= _RELSIZ ? _RELSIZ : cnt_relos;

		cnt_relos -= i;
		rd_relo(relobuf, i);
		relind = 0;
	}
	return &relobuf[relind++];
}

/* ------------------------------------------------------------------------- */

/*
 * Get the section contents in core of which the describing struct has index
 * `sectindex'. `Head' points to the header of the module.
 */
char* getemit(struct outhead* head, struct outsect* sects, int sectindex)
{
	char* ret;
	ind_t off;
	long flen;

	if (!incore)
	{
		flen = sects[sectindex].os_flen;
		if (flen < 0 || (uint64_t)flen > SIZE_MAX)
			return 0;
		ret = core_alloc(ALLOMODL, (size_t)flen);
		if (ret == (char*)0)
			return 0;
		rd_outsect(sectindex);
		rd_emit(ret, sects[sectindex].os_flen);
		return ret;
	}
	/*
	 * We have an offset in the contents of the final output
	 * "file" where normally the contents would be.
	 */
	off = *((ind_t*)(modulbase + IND_EMIT(*head)) + sectindex);
	return address(ALLOEMIT + sectindex, off);
}

char* getblk(long totalsz, long* pblksz, int sectindex)
{
	char* ret;
	long sz = (1L << 30);

	assert(!incore);

	while ((uint64_t)sz > SIZE_MAX)
		sz >>= 1;
	while (sz >= totalsz)
		sz >>= 1;
	while (sz)
	{
		ret = core_alloc(ALLOMODL, sz + RELO_LOOKAHEAD);
		if (ret != (char*)0)
		{
			rd_outsect(sectindex);
			*pblksz = sz;
			return ret;
		}
		sz >>= 1;
	}
	fatal("no space for section contents");
	return (char*)NULL;
}

void endemit(char* emit)
{
	core_free(ALLOMODL, emit);
}
