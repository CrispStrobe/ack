/*
 * a65lod - make a flat ROM image from an absolute ACK 6500 image.
 *
 * This is the 6500 counterpart of aslod.  A 6500 image is not a CP/M
 * .com: it has a zero-page section and a 16-bit address space, and the
 * useful output is a raw ROM window (32 KiB at 0x8000 on the eater65c02)
 * rather than everything the linker emitted.
 *
 * The section order is the one the 6500 code generator and runtime use
 * (sections are merged by index, so every module must declare the same
 * order):
 *
 *      0 .text      code (goes in the ROM window)
 *      1 .rom       read-only data (goes in the ROM window)
 *      2 .data      initialised data (copied to the .datacopy address and
 *                   moved to RAM by the startup code)
 *      3 .bss       uninitialised data (must be empty: cleared at startup)
 *      4 .end       the linker's end marker (must be empty)
 *      5 .zero      zero-page pseudo registers (must be empty)
 *      6 .vectors   reset/IRQ vectors at 0xFFFA (goes in the ROM window)
 *      7 .datacopy  ROM address for the .data image (itself empty)
 *
 * Anything outside that shape is refused rather than silently dropped.
 */

#include <ctype.h>
#include <errno.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "object.h"
#include "out.h"

#define SECT_TEXT 0
#define SECT_ROM 1
#define SECT_DATA 2
#define SECT_BSS 3
#define SECT_END 4
#define SECT_ZERO 5
#define SECT_VECTORS 6
#define SECT_DATACOPY 7

static const char* program = "a65lod";

static void fatal(const char* fmt, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", program);
	va_start(ap, fmt);
	vfprintf(stderr, fmt, ap);
	va_end(ap);
	fputc('\n', stderr);
	exit(1);
}

static void warning(const char* fmt, ...)
{
	va_list ap;

	fprintf(stderr, "%s: warning: ", program);
	va_start(ap, fmt);
	vfprintf(stderr, fmt, ap);
	va_end(ap);
	fputc('\n', stderr);
}

static uint32_t crc32(const unsigned char* p, size_t n)
{
	uint32_t crc = 0xFFFFFFFFu;
	size_t i;
	int k;

	for (i = 0; i < n; i++)
	{
		crc ^= p[i];
		for (k = 0; k < 8; k++)
			crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t) - (int)(crc & 1));
	}
	return crc ^ 0xFFFFFFFFu;
}

/*
 * modules/src/object/rd_bytes calls this when the input is truncated;
 * every tool that links object.a defines it.
 */
void rd_fatal(void)
{
	fprintf(stderr, "%s: read error\n", program);
	exit(2);
}

static void usage(void)
{
	fprintf(stderr,
	    "usage: %s [-v] [-x] [-b base] [-l size] <infile> [<outfile>]\n"
	    "  -b base   first address of the image (default 0x8000)\n"
	    "  -l size   size of the image window (default 0x8000)\n"
	    "  -x        write Intel HEX instead of a raw image\n"
	    "  -v        print a section map, checksum and usage on stderr\n",
	    program);
	exit(0);
}

static uint32_t number(const char* text, uint32_t maximum)
{
	const char* start = text;
	const char* digits;
	char* end;
	unsigned long value;

	while (isspace((unsigned char)*start))
		start++;
	digits = *start == '+' ? start + 1 : start;
	/* Some host libraries consume a bare hexadecimal prefix as zero. */
	if (digits[0] == '0' && (digits[1] == 'x' || digits[1] == 'X')
	    && !isxdigit((unsigned char)digits[2]))
		fatal("bad number '%s'", text);
	errno = 0;
	value = strtoul(text, &end, 0);
	if (text == end || *start == '-' || *end != '\0'
	    || errno == ERANGE || value > maximum)
		fatal("bad number '%s'", text);
	return (uint32_t)value;
}

int main(int argc, char** argv)
{
	struct outhead head;
	struct outsect sect[MAXSECT];
	unsigned char* image;
	unsigned char* used;
	uint32_t base = 0x8000;
	uint32_t size = 0x8000;
	uint32_t addr;
	long foff;
	unsigned int i;
	bool verbose = false;
	bool hexout = false;
	const char* infile = NULL;
	const char* outfile = NULL;
	FILE* out = stdout;

	program = argv[0];
	argv++;
	argc--;
	while (argc > 0 && argv[0][0] == '-')
	{
		switch (argv[0][1])
		{
			case 'h':
				usage();
				break;
			case 'v':
				verbose = true;
				break;
			case 'x':
				hexout = true;
				break;
			case 'b':
				if (argc < 2)
					fatal("-b needs an address");
				base = number(argv[1], 0xffff);
				argv++;
				argc--;
				break;
			case 'l':
				if (argc < 2)
					fatal("-l needs a size");
				size = number(argv[1], 0x10000);
				argv++;
				argc--;
				break;
			default:
				usage();
		}
		argv++;
		argc--;
	}
	if (argc < 1 || argc > 2)
		usage();
	infile = argv[0];
	outfile = argc > 1 ? argv[1] : NULL;

	if (size == 0 || size > 0x10000 - base)
		fatal("image window must fit in the 16-bit address space");

	if (!rd_open(infile))
		fatal("cannot open %s: %s", infile, strerror(errno));
	rd_ohead(&head);
	if (BADMAGIC(head))
		fatal("%s is not an ACK object file", infile);
	if (head.oh_nrelo != 0)
		fatal("%s still contains %u relocation records; link it first",
		    infile, (unsigned)head.oh_nrelo);
	if (head.oh_nsect < 5 || head.oh_nsect > SECT_DATACOPY + 1)
		fatal("%s has %u sections; a 6500 image must have 5 or 6 "
		      "(.text .rom .data .bss .end .zero .vectors .datacopy)",
		    infile, (unsigned)head.oh_nsect);
	rd_sect(sect, head.oh_nsect);

	image = calloc(size, 1);
	used = calloc(size, 1);
	if (!image || !used)
		fatal("out of memory");

	for (i = 0; i < head.oh_nsect; i++)
	{
		const char* what;
		unsigned char* buf = NULL;
		uint32_t dst;
		bool copy = false;

		switch (i)
		{
			case SECT_TEXT:
				what = ".text";
				copy = true;
				break;
			case SECT_ROM:
				what = ".rom";
				copy = true;
				break;
			case SECT_VECTORS:
				what = ".vectors";
				copy = true;
				break;
			case SECT_DATA:
				what = ".data";
				break;
			case SECT_BSS:
				what = ".bss";
				break;
			case SECT_END:
				what = ".end";
				break;
			case SECT_ZERO:
				what = ".zero";
				break;
			case SECT_DATACOPY:
				what = ".datacopy";
				break;
			default:
				fatal("unexpected section %u", i);
		}

		if (sect[i].os_flen == 0)
			continue;

		if (i == SECT_DATA)
		{
			/* The .data image lives in ROM at the .datacopy base;
			 * the startup code copies it to the RAM .data base. */
			if (head.oh_nsect <= SECT_DATACOPY || sect[SECT_DATACOPY].os_flen != 0)
				fatal(".data has contents but there is no empty .datacopy "
				      "section to hold its ROM image");
			dst = sect[SECT_DATACOPY].os_base;
		}
		else if (copy)
			dst = sect[i].os_base;
		else
			fatal("%s has %lu bytes of contents; only .text, .rom, .vectors "
			      "and .data may carry data",
			    what, (unsigned long)sect[i].os_flen);

		if (dst < base
		    || (uint64_t)dst + sect[i].os_flen > (uint64_t)base + size)
			fatal("%s (0x%lx..0x%lx) is outside the 0x%lx..0x%lx image",
			    what, (unsigned long)dst,
			    (unsigned long)(dst + sect[i].os_flen),
			    (unsigned long)base, (unsigned long)(base + size));

		buf = malloc(sect[i].os_flen);
		if (!buf)
			fatal("out of memory");
		rd_outsect((int)i);
		rd_emit((char*)buf, (long)sect[i].os_flen);

		foff = (long)(dst - base);
		for (addr = 0; addr < sect[i].os_flen; addr++)
		{
			if (used[foff + addr])
				fatal("%s overlaps another section at 0x%lx", what,
				    (unsigned long)(dst + addr));
			used[foff + addr] = 1;
			image[foff + addr] = buf[addr];
		}
		if (verbose)
			fprintf(stderr, "%-9s %04lx..%04lx (file 0x%lx)\n", what,
			    (unsigned long)dst,
			    (unsigned long)(dst + sect[i].os_flen),
			    (unsigned long)sect[i].os_foff);
		free(buf);
	}
	rd_close();

	if (outfile != NULL)
	{
		out = fopen(outfile, "wb");
		if (!out)
			fatal("cannot create %s: %s", outfile, strerror(errno));
	}

	if (hexout)
	{
		/* Intel HEX, 16 bytes per record, with absolute 16-bit addresses. */
		uint32_t at = 0;

		while (at < size)
		{
			unsigned sum;
			unsigned j;

			if (!used[at])
			{
				at++;
				continue;
			}
			{
				uint32_t n = 0;
				uint32_t address = base + at;

				while (at + n < size && used[at + n] && n < 16)
					n++;
				sum = (unsigned)(n + ((address >> 8) & 0xff) + (address & 0xff));
				fprintf(out, ":%02X%04X00", (unsigned)n,
				    (unsigned)address);
				for (j = 0; j < n; j++)
				{
					fprintf(out, "%02X", image[at + j]);
					sum += image[at + j];
				}
				fprintf(out, "%02X\n", (unsigned)(-sum & 0xff));
				at += n;
			}
		}
		fprintf(out, ":00000001FF\n");
	}
	else
		fwrite(image, 1, size, out);

	if (outfile != NULL)
		fclose(out);

	{
		uint32_t nused = 0;

		for (addr = 0; addr < size; addr++)
			nused += used[addr];
		if (verbose)
			fprintf(stderr,
			    "%lu/%lu bytes used in the %04lx..%04lx window; "
			    "crc32 %08lx\n",
			    (unsigned long)nused, (unsigned long)size,
			    (unsigned long)base, (unsigned long)(base + size),
			    (unsigned long)crc32(image, size));
	}
	free(image);
	free(used);
	return 0;
}
