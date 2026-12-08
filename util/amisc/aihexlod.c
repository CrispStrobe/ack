/*
 * aihexlod: absolute ack.out -> Intel HEX for the AVR (ATmega328P).
 *
 * The ATmega328P has separate address spaces: code lives in 32 KiB of flash
 * (0x0000-0x7FFF bytes) and variables in 2 KiB of SRAM (0x0100-0x08FF).  An
 * ack.out file numbers sections by name, not by space, so only `.text' and
 * `.rom' go into the HEX file; `.data' and `.bss' (which the linker places at
 * 0x0100) are refused because there is nowhere to put them in a flash image -
 * the startup code has to copy initialised data out of flash itself.
 *
 * Records are 16 data bytes each (the avr-objcopy default), type 00, with the
 * usual two's-complement checksum and the `:00000001FF' end record.
 *
 * The output is byte-identical to `avr-objcopy -O ihex' for the same image;
 * tests/mach-avr/run-tests.py checks that.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdarg.h>
#include "out.h"

#define FLASHSIZE 0x8000	/* 32 KiB of code, byte addresses */

struct outhead outhead;
struct outsect outsect[S_MAX];

/* The name table on disk is 12 bytes per entry (SZ_NAME): the 4-byte
 * offset/member union, the type, the description and the value.  struct
 * outname itself is wider than that on a 64-bit host, because its union
 * holds a pointer, so the entries are read into this. */
struct diskname
{
	uint32_t dn_off;	/* into the string area, as a file offset */
	uint16_t dn_type;
	uint16_t dn_desc;
	uint32_t dn_valu;
};

struct diskname outname[MAXSECT + 1];
char *stringarea;

static char *program = "aihexlod";

static void fatal(const char *fmt, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", program);
	va_start(ap, fmt);
	vfprintf(stderr, fmt, ap);
	va_end(ap);
	fprintf(stderr, "\n");
	exit(1);
}

static void readhead(FILE *f)
{
	if (fread(&outhead, SZ_HEAD, 1, f) != 1)
		fatal("cannot read the header (this isn't an ack.out file)");
	if (BADMAGIC(outhead))
		fatal("this isn't an ack.out file");
	if (HAS_WIDE_MARKER(outhead))
		fatal("wide object not supported\n");
	if (outhead.oh_nsect > MAXSECT)
		fatal("too many sections");
	if (outhead.oh_nsect &&
	    fread(outsect, SZ_SECT, outhead.oh_nsect, f) != outhead.oh_nsect)
		fatal("cannot read the section table");

	/* the name table follows the emitted bytes and the relocations */
	if (outhead.oh_nname)
	{
		long off = OFF_NAME(outhead);

		if (fseek(f, off, SEEK_SET) != 0)
			fatal("cannot seek to the name table");
		if (fread(outname, SZ_NAME, outhead.oh_nname, f) !=
		    outhead.oh_nname || SZ_NAME != sizeof(struct diskname))
			fatal("cannot read the name table");
		stringarea = malloc(outhead.oh_nchar ? outhead.oh_nchar : 1);
		if (!stringarea)
			fatal("out of memory");
		if (outhead.oh_nchar &&
		    fread(stringarea, 1, outhead.oh_nchar, f) !=
		    outhead.oh_nchar)
			fatal("cannot read the string area");
	}
}

/* the name of a section, from its entry in the name table */
static const char *sectname(int index)
{
	int i;

	for (i = 0; i < outhead.oh_nname; i++)
		if ((outname[i].dn_type & S_SCT) &&
		    (outname[i].dn_type & S_TYP) == S_MIN + index)
		{
			long off = (long)outname[i].dn_off - OFF_CHAR(outhead);

			if (off < 0 || (outhead.oh_nchar && off >= outhead.oh_nchar))
				return "?";
			return stringarea + off;
		}
	return "?";
}

static int hexdigits[256];
static bool hexready = false;

static void putrecord(FILE *out, unsigned long addr, const unsigned char *d,
	int n)
{
	unsigned sum;
	int i;

	fprintf(out, ":%02X%04lX00", n, addr & 0xffff);
	sum = n + ((addr >> 8) & 0xff) + (addr & 0xff);
	for (i = 0; i < n; i++)
	{
		fprintf(out, "%02X", d[i]);
		sum += d[i];
	}
	fprintf(out, "%02X\n", (unsigned)((-(int)sum) & 0xff));
}

int main(int argc, char *argv[])
{
	FILE *in, *out = stdout;
	char *inname = NULL, *outname_file = NULL;
	unsigned char buf[16];
	int i;

	(void)hexdigits;
	(void)hexready;

	for (i = 1; i < argc; i++)
	{
		if (strcmp(argv[i], "-o") == 0 && i + 1 < argc)
			outname_file = argv[++i];
		else if (argv[i][0] == '-' && argv[i][1])
			fatal("unknown option %s", argv[i]);
		else if (inname)
			fatal("only one input file");
		else
			inname = argv[i];
	}
	if (!inname)
		fatal("usage: aihexlod [-o out.hex] prog.out");

	in = fopen(inname, "rb");
	if (!in)
		fatal("cannot open %s", inname);
	if (outname_file)
	{
		out = fopen(outname_file, "w");
		if (!out)
			fatal("cannot create %s", outname_file);
	}

	readhead(in);
	for (i = 0; i < outhead.oh_nsect; i++)
	{
		/* A linked ack.out has no section *names* (led writes the
		 * entries with a zero name offset), so the space a section
		 * belongs to is decided by its base: the platform links
		 * .text at 0 in flash and .data/.bss at 0x100 in SRAM. */
		unsigned long base = outsect[i].os_base;
		unsigned long len = outsect[i].os_flen;
		const char *name = (base == 0) ? ".text" : "not flash";
		unsigned long done = 0;

		if (len == 0)
			continue;
		if (base != 0)
		{
			fprintf(stderr,
			    "%s: warning: section %s at 0x%lx is not flash; "
			    "left out of the HEX file\n",
			    program, name, base);
			continue;
		}
		if (base + len > FLASHSIZE)
			fatal("%s at 0x%lx..0x%lx does not fit in %d bytes of "
			      "flash", name, base, base + len - 1, FLASHSIZE);
		if (fseek(in, outsect[i].os_foff, SEEK_SET) != 0)
			fatal("cannot seek into %s", inname);

		while (done < len)
		{
			int n = (len - done > 16) ? 16 : (int)(len - done);

			if (fread(buf, 1, n, in) != (size_t)n)
				fatal("short read in %s", inname);
			putrecord(out, base + done, buf, n);
			done += n;
		}
	}

	fprintf(out, ":00000001FF\n");
	if (out != stdout)
		fclose(out);
	fclose(in);
	return 0;
}
