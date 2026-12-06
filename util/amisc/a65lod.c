/*
 * a65lod - make a flat ROM image from an absolute ACK 6500 image.
 *
 * This is the 6500 counterpart of aslod.  A 6500 image is not a CP/M
 * .com: it has a zero-page section and a 16-bit address space, and the
 * useful output is a raw ROM window (32 KiB at 0x8000 on the eater65c02)
 * rather than everything the linker emitted.
 *
 * The section order is the one the 6500 code generator and runtime use:
 *
 *      0 .zero     zero-page pseudo registers (must be empty)
 *      1 .text     code (goes in the ROM window)
 *      2 .rom      read-only data (goes in the ROM window)
 *      3 .data     initialised data (must be empty until a startup copy
 *                  routine and its ROM source are defined)
 *      4 .bss      uninitialised data (must be empty: cleared at startup)
 *      5 .end      the linker's end marker (must be empty)
 *
 * Anything outside that shape is refused rather than silently dropped.
 */

#include <errno.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "object.h"
#include "out.h"

#define SECT_ZERO 0
#define SECT_TEXT 1
#define SECT_ROM 2
#define SECT_DATA 3
#define SECT_BSS 4
#define SECT_END 5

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
				base = (uint32_t)strtoul(argv[1], NULL, 0);
				argv++;
				argc--;
				break;
			case 'l':
				if (argc < 2)
					fatal("-l needs a size");
				size = (uint32_t)strtoul(argv[1], NULL, 0);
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

	if (!rd_open(infile))
		fatal("cannot open %s: %s", infile, strerror(errno));
	rd_ohead(&head);
	if (BADMAGIC(head))
		fatal("%s is not an ACK object file", infile);
	if (head.oh_nrelo != 0)
		fatal("%s still contains %u relocation records; link it first",
		    infile, (unsigned)head.oh_nrelo);
	if (head.oh_nsect < 5 || head.oh_nsect > SECT_END + 1)
		fatal("%s has %u sections; a 6500 image must have 5 or 6 "
		      "(.zero .text .rom .data .bss [.end])",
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

		switch (i)
		{
			case SECT_ZERO:
				what = ".zero";
				break;
			case SECT_TEXT:
				what = ".text";
				break;
			case SECT_ROM:
				what = ".rom";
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
			default:
				fatal("unexpected section %u", i);
		}

		if (sect[i].os_flen != 0)
		{
			if (i != SECT_TEXT && i != SECT_ROM)
				fatal("%s has %lu bytes of contents: initialised "
				      "data needs a ROM-to-RAM copy and there is "
				      "no startup convention for it yet",
				    what, (unsigned long)sect[i].os_flen);
		}
		if (sect[i].os_flen == 0)
			continue;
		if (sect[i].os_base < base
		    || (uint64_t)sect[i].os_base + sect[i].os_flen > (uint64_t)base + size)
			fatal("%s (0x%lx..0x%lx) is outside the 0x%lx..0x%lx image",
			    what, (unsigned long)sect[i].os_base,
			    (unsigned long)(sect[i].os_base + sect[i].os_flen),
			    (unsigned long)base, (unsigned long)(base + size));

		buf = malloc(sect[i].os_flen);
		if (!buf)
			fatal("out of memory");
		rd_outsect((int)i);
		rd_emit((char*)buf, (long)sect[i].os_flen);

		foff = (long)(sect[i].os_base - base);
		for (addr = 0; addr < sect[i].os_flen; addr++)
		{
			if (used[foff + addr])
				fatal("%s overlaps another section at 0x%lx", what,
				    (unsigned long)(sect[i].os_base + addr));
			used[foff + addr] = 1;
			image[foff + addr] = buf[addr];
		}
		if (verbose)
			fprintf(stderr, "%-6s %04lx..%04lx (file 0x%lx)\n", what,
			    (unsigned long)sect[i].os_base,
			    (unsigned long)(sect[i].os_base + sect[i].os_flen),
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
		/* Intel HEX, 16 bytes per record, addresses relative to base. */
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

				while (at + n < size && used[at + n] && n < 16)
					n++;
				sum = (unsigned)(n + ((at >> 8) & 0xff) + (at & 0xff));
				fprintf(out, ":%02X%04X00", (unsigned)n,
				    (unsigned)((base + at) & 0xffff));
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
