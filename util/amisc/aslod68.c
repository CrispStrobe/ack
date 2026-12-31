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
bool output_created = false;

#define readf(a, b, c) fread((a), (b), (size_t)(c), input)
#define writef(a, b, c) fwrite((a), (b), (size_t)(c), output)

bool verbose = false;

/* Segment numbers understood by aslod. */

enum
{
	ZERO = 0,
	TEXT,
	ROM,
	DATA,
	BSS,
	END,
	NUM_SEGMENTS
};

/* plathome */

enum
{
	NO_PLAT = 0,
	EMU6800,
};
int plat = NO_PLAT;

/* Produce an error message and exit. */

#ifndef NORETURN
#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L
#define NORETURN _Noreturn
#else
#define NORETURN
#endif
#endif

NORETURN void fatal(const char* s, ...)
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
			if (readf(buffer, 1, blocksize) != blocksize)
				fatal("unexpected end of input");
			if (writef(buffer, 1, blocksize) != blocksize)
				fatal("write error");
			n -= (uint32_t)blocksize;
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
			if (writef(buffer, 1, blocksize) != blocksize)
				fatal("write error");
			n -= blocksize;
		}
	}
}

void emitprefixfile(void)
{
	char buffer[BUFSIZ];
	size_t blocksize;
	FILE* fp = fopen(prefixfile, "rb");

	if (!fp)
		fatal("unable to open prefix file.");

	while ((blocksize = fread(buffer, 1, BUFSIZ, fp)) != 0)
	{
		if (writef(buffer, 1, blocksize) != blocksize)
		{
			fclose(fp);
			fatal("write error");
		}
	}
	if (ferror(fp))
	{
		fclose(fp);
		fatal("failed to read prefix file.");
	}

	fclose(fp);
}

/* add zero page padding */
void emitemu6800header(void)
{
	char buffer[256];
	int i;

	for (i=0; i<256; i++) 
	{
		buffer[i] = 0;
	}
	if (writef(buffer, 1, 256) != 256)
		fatal("write error");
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
				fprintf(stderr, "%s: Syntax: aslod [-h] <inputfile> <outputfile>\n", program);
				exit(0);

			case 'v':
				verbose = true;
				break;

			case 'p':
				argv++;
				argc--;
				if (argc < 2)
					goto syntaxerror;
				prefixfile = argv[1];
				break;

			case 'm':
				if (!strcmp(&argv[1][2],"e6800"))
					plat = EMU6800;
				else
					fatal("bad plathome '%s'",&argv[1][2]);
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
	if (!((outhead.oh_nsect == NUM_SEGMENTS) || (outhead.oh_nsect == (NUM_SEGMENTS + 1))))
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

	if (outsect[BSS].os_flen != 0) {
		fprintf(stderr, ".bss size %" PRIu32 "\n", (uint32_t)outsect[BSS].os_flen);
//		fatal("the bss space contains initialized data.");
	}

	if (!follows(&outsect[BSS], &outsect[DATA]))
		fatal("the bss segment must follow the data segment.");

	if (!follows(&outsect[ROM], &outsect[TEXT]))
		fatal("the rom segment must follow the text segment.");

	if (!follows(&outsect[DATA], &outsect[ROM]))
		fatal("the data segment must follow the rom segment.");

	/* Check for an optional end segment (which is otherwise
	 * ignored). */

	if (outhead.oh_nsect == (NUM_SEGMENTS + 1))
	{
		if (!follows(&outsect[NUM_SEGMENTS], &outsect[BSS]))
			fatal("end segment must follow bss");
		if (outsect[NUM_SEGMENTS].os_size != 0)
			fatal("end segment must be empty");
	}

	/* Open the output file only after all input layout checks pass. */

	if (outputfile)
	{
		output = fopen(outputfile, "wb");
		if (!output)
			fatal("unable to open output file.");
		output_created = true;
	}

	/* And go! */

	if (prefixfile)
		emitprefixfile();
	if (plat == EMU6800)
		emitemu6800header();

	emits(&outsect[TEXT], &outsect[ROM]);
	emits(&outsect[ROM], &outsect[DATA]);
	emits(&outsect[DATA], NULL);

	if (fflush(output) || ferror(output))
		fatal("output write error");
	if (outputfile)
	{
		int result = fclose(output);
		output = NULL;
		if (result)
			fatal("output write error");
		/* mode = 0755 in standard UNIX */
		chmod(outputfile, S_IRWXU | S_IRGRP | S_IXGRP | S_IROTH | S_IXOTH);
	}
	/* Summarise what we've done. */

	if (verbose)
	{
		uint32_t ss = 0;
		printf(" zero : %08" PRIx32 "\n", outsect[ZERO].os_base);
		printf(" zero = %08" PRIx32 "\n", outsect[ZERO].os_size);
		printf(" text : %08" PRIx32 "\n", outsect[TEXT].os_base);
		printf(" text = %08" PRIx32 "\n", outsect[TEXT].os_size);
		printf(" rom  : %08" PRIx32 "\n", outsect[ROM].os_base);
		printf(" rom  = %08" PRIx32 "\n", outsect[ROM].os_size);
		printf(" data : %08" PRIx32 "\n", outsect[DATA].os_base);
		printf(" data = %08" PRIx32 "\n", outsect[DATA].os_size);
		printf(" bss  : %08" PRIx32 "\n", outsect[BSS].os_base);
		printf(" bss  = %08" PRIx32 "\n", outsect[BSS].os_size);
		ss += outsect[ZERO].os_size;
		ss += outsect[TEXT].os_size;
		ss += outsect[ROM].os_size;
		ss += outsect[DATA].os_size;
		ss += outsect[BSS].os_size;
		printf("TOTAL = %08" PRIx32 "\n", ss);
	}

	return 0;
}
