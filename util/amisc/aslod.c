/*
 * Simple tool to produce a memory dump for an absolute
 * ack.out file. Suitable for noddy operating systems
 * like DOS, CP/M, Arthur, etc. Also useful for RAM
 * images (but *not* ROM images, note) and, more
 * importantly, general test purposes.
 *
 * Mostly pinched from the ARM cv (and then rewritten in
 * ANSI C). Which, according to the comment, was pinched
 * from m68k2; therefore I am merely continuing a time-
 * honoured tradition.
 *
 * (I was 10 when the original for this was checked into
 * CVS...)
 *
 * dtrg, 2006-10-17
 */

#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdbool.h>
#include <ctype.h>
#include <errno.h>
#include <string.h>
#include <inttypes.h>
#include <unistd.h>
#include <sys/stat.h>
#include "out.h"

#define ASSERT(x)                                                                                  \
	switch (2)                                                                                     \
	{                                                                                              \
		case 0:                                                                                    \
		case (x):;                                                                                 \
	}

/*
 * Header and section table of ack object file.
 */

struct outhead outhead;
struct outsect outsect[S_MAX];
char* stringarea;

char* outputfile = NULL; /* Name of output file, or NULL */
char* prefixfile = NULL; /* Name of prefix file, or NULL */
char* program; /* Name of current program: argv[0] */

FILE* input; /* Input stream */
FILE* output; /* Output stream */
FILE* prefix;
bool output_created = false;

bool hexout = false;      /* -x: Intel HEX instead of a binary image */
unsigned char* hexbuf;    /* the image, collected for -x */
size_t hexlen, hexcap;

void fatal(const char* s, ...);

static void writef(const void* data, size_t n)
{
	if (!hexout)
	{
		if (fwrite(data, 1, n, output) != n)
			fatal("output write error");
		return;
	}
	if (n > 0x10000 - hexlen)
		fatal("image is larger than 64 KB; Intel HEX here is 16-bit.");
	if (hexlen + n > hexcap)
	{
		hexcap = (hexlen + n) * 2 + 4096;
		if (hexcap > 0x10000)
			hexcap = 0x10000;
		hexbuf = realloc(hexbuf, hexcap);
		if (!hexbuf)
			fatal("out of memory");
	}
	if (n)
		memcpy(hexbuf + hexlen, data, n);
	hexlen += n;
}

/* Write the collected image as Intel HEX, 16 bytes per record, from
 * address 0. */
static void writehex(void)
{
	size_t at = 0;
	while (at < hexlen)
	{
		size_t n = hexlen - at > 16 ? 16 : hexlen - at;
		unsigned sum = n + ((at >> 8) & 0xff) + (at & 0xff);
		size_t i;
		fprintf(output, ":%02X%04X00", (unsigned)n, (unsigned)(at & 0xffff));
		for (i = 0; i < n; i++)
		{
			fprintf(output, "%02X", hexbuf[at + i]);
			sum += hexbuf[at + i];
		}
		fprintf(output, "%02X\n", (unsigned)(-sum & 0xff));
		at += n;
	}
	fprintf(output, ":00000001FF\n");
}

bool verbose = false;
bool romimage = false;
uint32_t romlimit = 0;
uint32_t ramlimit = 0;
uint32_t idatalimit = 0;

/* Segment numbers understood by aslod. */

enum
{
	TEXT = 0,
	ROM,
	DATA,
	BSS,
	NUM_SEGMENTS
};

/* i51 (mach/i51/README): after the end segment, the variables in the
 * 8051's internal RAM -- initialised (IDATA), then cleared (IBSS). The
 * initial values of IDATA follow DATA's in the image. */
enum
{
	END = NUM_SEGMENTS,
	IDATA,
	IBSS,
	NUM_I51_SEGMENTS
};

/* Produce an error message and exit. */

void fatal(const char* s, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", program);

	va_start(ap, s);
	vfprintf(stderr, s, ap);
	va_end(ap);

	fprintf(stderr, "\n");

	if (output_created)
	{
		if (output)
			fclose(output);
		unlink(outputfile);
	}
	exit(1);
}

/* Limits are target constants, not host unsigned longs. */

static uint32_t number(const char* text)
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
	    || errno == ERANGE || value > UINT32_MAX)
		fatal("bad number '%s'", text);
	return (uint32_t)value;
}

/* Calculate the result of a aligned to b (rounding up if necessary). */

uint64_t align(uint64_t a, uint32_t b)
{
	a += b - 1;
	return a - a % b;
}

int follows(struct outsect* pa, struct outsect* pb)
{
	/* return 1 if pa follows pb */

	return (pa->os_base == align((uint64_t)pb->os_base + pb->os_size, pa->os_lign));
}

/* Copies the contents of a section from the input stream
 * to the output stream, zero filling any uninitialised
 * space. */

void emits(struct outsect* section, struct outsect* nextsect)
{
	char buffer[BUFSIZ];
	uint64_t real_size;

	/* Copy the actual data. */

	{
		uint32_t n = section->os_flen;
		while (n > 0)
		{
			size_t blocksize = (n > BUFSIZ) ? BUFSIZ : n;
			if (fread(buffer, 1, blocksize, input) != blocksize)
				fatal("failed to read section data.");
			writef(buffer, blocksize);
			n -= blocksize;
		}
	}

	/* Calculate the actual size of the section in the final memory
	 * layout.  Take into account the next section's alignment, if any.  */
	real_size = section->os_size;
	if (nextsect)
		real_size = align((uint64_t)section->os_base + real_size, nextsect->os_lign) - section->os_base;

	/* Zero fill any remaining space. */

	if (section->os_flen != real_size)
	{
		uint64_t n = real_size - section->os_flen;
		memset(buffer, 0, BUFSIZ);

		while (n > 0)
		{
			size_t blocksize = (n > BUFSIZ) ? BUFSIZ : (size_t)n;
			writef(buffer, blocksize);
			n -= blocksize;
		}
	}
}

void emitprefixfile(void)
{
	char buffer[BUFSIZ];
	size_t blocksize;

	while ((blocksize = fread(buffer, 1, BUFSIZ, prefix)) != 0)
		writef(buffer, blocksize);
	if (ferror(prefix))
		fatal("failed to read prefix file.");
	fclose(prefix);
}

/* Macros from modules/src/object/obj.h */
#define Xchar(ch) ((ch)&0377)
#define uget2(c) (Xchar((c)[0]) | ((unsigned)Xchar((c)[1]) << 8))
#define get4(c) ((uint32_t)uget2(c) | ((uint32_t)uget2((c) + 2) << 16))

/* Read the ack.out file header. */

int rhead(FILE* f, struct outhead* head)
{
	char buf[SZ_HEAD], *c;

	if (fread(buf, sizeof(buf), 1, f) != 1)
		return 0;

	c = buf;
	head->oh_magic = uget2(c);
	c += 2;
	head->oh_stamp = uget2(c);
	c += 2;
	head->oh_flags = uget2(c);
	c += 2;
	head->oh_nsect = uget2(c);
	c += 2;
	head->oh_nrelo = uget2(c);
	c += 2;
	head->oh_nname = uget2(c);
	c += 2;
	head->oh_nemit = get4(c);
	c += 4;
	head->oh_nchar = get4(c);
	return 1;
}

/* Read an ack.out section header. */

int rsect(FILE* f, struct outsect* sect)
{
	char buf[SZ_SECT], *c;

	if (fread(buf, sizeof(buf), 1, f) != 1)
		return 0;

	c = buf;
	sect->os_base = get4(c);
	c += 4;
	sect->os_size = get4(c);
	c += 4;
	sect->os_foff = get4(c);
	c += 4;
	sect->os_flen = get4(c);
	c += 4;
	sect->os_lign = get4(c);
	return 1;
}

int main(int argc, char* argv[])
{
	uint64_t image;

	/* General housecleaning and setup. */

	input = stdin;
	output = stdout;
	program = argv[0];

	/* Read in and process any flags. */

	while ((argc > 1) && (argv[1][0] == '-'))
	{
		switch (argv[1][1])
		{
			case 'h':
				fprintf(stderr, "%s: Syntax: aslod [-h] [-v] [-r] [-x] [-l limit] [-m ramlimit] [-i idatalimit] [-p prefixfile] <inputfile> <outputfile>\n", program);
				exit(0);

			case 'v':
				verbose = true;
				break;

			case 'r':
				romimage = true;
				break;

			case 'x':
				hexout = true;
				break;

			case 'l':
				argv++;
				argc--;
				if (argc < 2)
					goto syntaxerror;
				romlimit = number(argv[1]);
				break;

			case 'm':
				argv++;
				argc--;
				if (argc < 2)
					goto syntaxerror;
				ramlimit = number(argv[1]);
				break;

			case 'i':
				argv++;
				argc--;
				if (argc < 2)
					goto syntaxerror;
				idatalimit = number(argv[1]);
				break;

			case 'p':
				argv++;
				argc--;
				if (argc < 2)
					goto syntaxerror;
				prefixfile = argv[1];
				break;

			default:
			syntaxerror:
				fatal("syntax error --- try -h for help");
		}

		argv++;
		argc--;
	}

	/* Process the rest of the arguments. */

	switch (argc)
	{
		case 1: /* No parameters --- read from stdin, write to stdout. */
			break;

		case 3: /* Both input and output files specified. */
			outputfile = argv[2];
			/* fall through */

		case 2: /* Input file specified. */
			input = fopen(argv[1], "rb");
			if (!input)
				fatal("unable to open input file.");
			break;

		default:
			goto syntaxerror;
	}

	/* Read and check the ack.out file header. */

	if (!rhead(input, &outhead))
		fatal("failed to read file header.");
	if (BADMAGIC(outhead))
		fatal("this isn't an ack object file.");
	if (HAS_WIDE_MARKER(outhead))
		fatal("wide object not supported");
	if (outhead.oh_nrelo > 0)
		fprintf(stderr, "Warning: relocation information present.");
	if (!((outhead.oh_nsect == NUM_SEGMENTS) || (outhead.oh_nsect == (NUM_SEGMENTS + 1))
		|| (outhead.oh_nsect == NUM_I51_SEGMENTS)))
		fatal("the input file must have %d sections, not %u.", NUM_SEGMENTS,
			(unsigned)outhead.oh_nsect);

	/* Read in the section headers. */

	{
		int i;
		for (i = 0; i < outhead.oh_nsect; i++)
		{
			if (!rsect(input, &outsect[i]))
				fatal("failed to read section header %d.", i);
			if (outsect[i].os_lign == 0)
				fatal("section %d has zero alignment.", i);
			if (outsect[i].os_flen > outsect[i].os_size)
				fatal("section %d has more file data than its size.", i);
			if ((uint64_t)outsect[i].os_base + outsect[i].os_size > (UINT64_C(1) << 32))
				fatal("section %d exceeds 32-bit addresses.", i);
		}
	}

	/* A few checks */

	if (outsect[BSS].os_flen != 0)
		fatal("the bss space contains initialized data.");

	if (!follows(&outsect[BSS], &outsect[DATA]))
		fatal("the bss segment must follow the data segment.");

	if (!follows(&outsect[ROM], &outsect[TEXT]))
		fatal("the rom segment must follow the text segment.");

	/* In a ROM image, DATA runs from RAM elsewhere; its initial
	 * contents are stored straight after ROM for startup code to copy. */
	if (!romimage && !follows(&outsect[DATA], &outsect[ROM]))
		fatal("the data segment must follow the rom segment.");

	if (outhead.oh_nsect == NUM_I51_SEGMENTS)
	{
		if (outsect[IBSS].os_flen != 0)
			fatal("the ibss space contains initialized data.");
		if (!follows(&outsect[IBSS], &outsect[IDATA]))
			fatal("the ibss segment must follow the idata segment.");
	}

	/* Count the bytes actually emitted, including inter-segment alignment.
	 * In ROM mode the RAM copies are packed immediately after ROM. */
	image = (uint64_t)outsect[ROM].os_base + outsect[ROM].os_size;
	if (!romimage)
		image = align(image, outsect[DATA].os_lign);
	image = image - outsect[TEXT].os_base + outsect[DATA].os_size;
	if (outhead.oh_nsect == NUM_I51_SEGMENTS)
		image += outsect[IDATA].os_size;
	if (romlimit && image > romlimit)
		fatal("image is %" PRIu64 " bytes; the limit is %" PRIu32 ".", image, romlimit);
	if (hexout && image > 0x10000)
		fatal("image is larger than 64 KB; Intel HEX here is 16-bit.");

	/* Data and BSS must end at or below ramlimit (on i51: the EM stack
	 * top less the stack a program needs at reset, the startup check). */
	if (ramlimit)
	{
		uint64_t end = (uint64_t)outsect[BSS].os_base + outsect[BSS].os_size;
		if (end > ramlimit)
			fatal("data and bss end at 0x%" PRIx64 "; the limit is 0x%" PRIx32
				" (RAM below the stack).", end, ramlimit);
	}

	/* The variables in internal RAM must leave the hardware stack its
	 * room (on i51: they end at or below idatalimit). */
	if (idatalimit && outhead.oh_nsect == NUM_I51_SEGMENTS)
	{
		uint64_t end = (uint64_t)outsect[IBSS].os_base + outsect[IBSS].os_size;
		if (end > idatalimit)
			fatal("idata variables end at 0x%" PRIx64 "; the limit is 0x%" PRIx32
				" (RAM below the hardware stack).", end, idatalimit);
	}

	/* Check for an optional end segment (which is otherwise
	 * ignored). */

	if (outhead.oh_nsect >= (NUM_SEGMENTS + 1))
	{
		if (!follows(&outsect[NUM_SEGMENTS], &outsect[BSS]))
			fatal("end segment must follow bss");
		if (outsect[NUM_SEGMENTS].os_size != 0)
			fatal("end segment must be empty");
	}

	/* And go! */

	if (prefixfile)
	{
		prefix = fopen(prefixfile, "rb");
		if (!prefix)
			fatal("unable to open prefix file.");
		if (hexout)
		{
			emitprefixfile();
			if (image > 0x10000 - hexlen)
				fatal("image is larger than 64 KB; Intel HEX here is 16-bit.");
		}
	}
	/* Do not replace an existing destination for invalid options or layout. */
	if (outputfile)
	{
		output = fopen(outputfile, "wb");
		if (!output)
			fatal("unable to open output file.");
		output_created = true;
	}
	if (prefixfile && !hexout)
		emitprefixfile();
	emits(&outsect[TEXT], &outsect[ROM]);
	emits(&outsect[ROM], romimage ? NULL : &outsect[DATA]);
	emits(&outsect[DATA], NULL);
	if (outhead.oh_nsect == NUM_I51_SEGMENTS)
		emits(&outsect[IDATA], NULL); /* BSS and END hold no bytes */

	if (hexout)
	{
		writehex();
	}
	if (ferror(output) || fflush(output) != 0)
		fatal("output write error");
	if (outputfile)
	{
		int result = fclose(output);
		output = NULL;
		if (result != 0)
			fatal("output write error");
		/* mode = 0755 in standard UNIX */
		chmod(outputfile, S_IRWXU | S_IRGRP | S_IXGRP | S_IROTH | S_IXOTH);
	}
	/* Summarise what we've done. */

	if (verbose)
	{
		uint64_t ss = 0;
		printf(" base : %08" PRIx32 "\n", outsect[TEXT].os_base);
		printf(" text = %08" PRIx32 "\n", outsect[TEXT].os_size);
		printf(" rom  = %08" PRIx32 "\n", outsect[ROM].os_size);
		printf(" data = %08" PRIx32 "\n", outsect[DATA].os_size);
		printf(" bss  = %08" PRIx32 "\n", outsect[BSS].os_size);
		ss += outsect[TEXT].os_size;
		ss += outsect[ROM].os_size;
		ss += outsect[DATA].os_size;
		ss += outsect[BSS].os_size;
		printf("TOTAL = %08" PRIx64 "\n", ss);
	}

	return 0;
}
