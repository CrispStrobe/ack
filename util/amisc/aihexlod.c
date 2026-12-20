/*
 * aihexlod: absolute ack.out -> Intel HEX for the AVR (ATmega328P).
 *
 * The ATmega328P has separate address spaces: code lives in 32 KiB of flash
 * (0x0000-0x7FFF bytes) and variables in 2 KiB of SRAM (0x0100-0x08FF).  A
 * linked ack.out file has no section names.  Sections at base zero are
 * emitted as flash; nonzero initialized sections (including SRAM at 0x0100)
 * are warned about and skipped.  Startup code has to copy initialized data
 * out of flash itself.
 *
 * Records are 16 data bytes each (the avr-objcopy default), type 00, with the
 * usual two's-complement checksum and the `:00000001FF' end record.
 *
 * scripts/test-aihexlod.py checks exact bytes and checksums with an
 * independent Intel HEX oracle.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdarg.h>
#include <limits.h>
#include "out.h"

#define FLASHSIZE 0x8000	/* 32 KiB of code, byte addresses */

static struct outhead outhead;
static struct outsect outsect[MAXSECT];
static char *program = "aihexlod";
static FILE *output;
static const char *outputname;

static void fatal(const char *fmt, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", program);
	va_start(ap, fmt);
	vfprintf(stderr, fmt, ap);
	va_end(ap);
	fprintf(stderr, "\n");
	if (outputname)
	{
		if (output)
			fclose(output);
		remove(outputname);
	}
	exit(1);
}

static uint16_t get16(const unsigned char *p)
{
	return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t get32(const unsigned char *p)
{
	return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
	       ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static size_t readhead(FILE *f)
{
	unsigned char buf[SZ_HEAD];
	size_t flash_size = 0;
	int i;

	/* ACK disk fields are little-endian, independently of the host ABI. */
	if (fread(buf, 1, SZ_HEAD, f) != SZ_HEAD)
		fatal("cannot read the header (this isn't an ack.out file)");
	outhead.oh_magic = get16(buf);
	outhead.oh_stamp = get16(buf + 2);
	outhead.oh_flags = get16(buf + 4);
	outhead.oh_nsect = get16(buf + 6);
	if (BADMAGIC(outhead))
		fatal("this isn't an ack.out file");
	if (HAS_WIDE_MARKER(outhead))
		fatal("wide object not supported");
	if (outhead.oh_nsect > MAXSECT)
		fatal("too many sections");
	for (i = 0; i < outhead.oh_nsect; i++)
	{
		unsigned char sect[SZ_SECT];
		if (fread(sect, 1, SZ_SECT, f) != SZ_SECT)
			fatal("cannot read the section table");
		outsect[i].os_base = get32(sect);
		outsect[i].os_size = get32(sect + 4);
		outsect[i].os_foff = get32(sect + 8);
		outsect[i].os_flen = get32(sect + 12);
		outsect[i].os_lign = get32(sect + 16);
	}

	/* Only section addresses and emitted bytes determine the HEX image.
	 * Symbol/string tables are not needed, regardless of their entry count.
	 * Check every contributing section before replacing a destination. */
	for (i = 0; i < outhead.oh_nsect; i++)
		if (outsect[i].os_base == 0 && outsect[i].os_flen)
		{
			if (outsect[i].os_flen > FLASHSIZE)
				fatal(".text at 0x0..0x%lx does not fit in %d bytes of flash",
				      (unsigned long)outsect[i].os_flen - 1, FLASHSIZE);
#if LONG_MAX < UINT32_MAX
			if (outsect[i].os_foff > (uint32_t)LONG_MAX)
				fatal("flash section offset does not fit host file positions");
#endif
			flash_size += outsect[i].os_flen;
		}
	return flash_size;
}

/* Snapshot contributing bytes before opening the destination. The header
 * checks bound this buffer to MAXSECT * FLASHSIZE bytes. */
static void readflash(FILE *in, const char *inname, unsigned char *data)
{
	int i;

	for (i = 0; i < outhead.oh_nsect; i++)
	{
		size_t len = outsect[i].os_flen;
		if (outsect[i].os_base != 0 || !len)
			continue;
		if (fseek(in, (long)outsect[i].os_foff, SEEK_SET) != 0)
			fatal("cannot seek into %s", inname);
		if (fread(data, 1, len, in) != len)
			fatal("short read in %s", inname);
		data += len;
	}
}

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
	FILE *in;
	char *inname = NULL, *outname_file = NULL;
	unsigned char *flash;
	const unsigned char *data;
	size_t flash_size;
	int i;

	output = stdout;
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
	flash_size = readhead(in);
	flash = malloc(flash_size ? flash_size : 1);
	if (!flash)
		fatal("out of memory");
	readflash(in, inname, flash);
	fclose(in);
	data = flash;
	if (outname_file)
	{
		output = fopen(outname_file, "w");
		if (!output)
			fatal("cannot create %s", outname_file);
		outputname = outname_file;
	}

	for (i = 0; i < outhead.oh_nsect; i++)
	{
		/* A linked ack.out has no section *names* (led writes the
		 * entries with a zero name offset), so the space a section
		 * belongs to is decided by its base: the platform links
		 * .text at 0 in flash and .data/.bss at 0x100 in SRAM. */
		unsigned long base = outsect[i].os_base;
		unsigned long len = outsect[i].os_flen;
		unsigned long done = 0;

		if (len == 0)
			continue;
		if (base != 0)
		{
			fprintf(stderr,
			    "%s: warning: section not flash at 0x%lx is not flash; "
			    "left out of the HEX file\n",
			    program, base);
			continue;
		}
		while (done < len)
		{
			int n = (len - done > 16) ? 16 : (int)(len - done);

			putrecord(output, done, data + done, n);
			done += n;
		}
		data += len;
	}
	free(flash);

	fprintf(output, ":00000001FF\n");
	if (fflush(output) != 0 || ferror(output))
		fatal("write error");
	if (outputname)
	{
		FILE *out = output;
		output = NULL;
		if (fclose(out) != 0)
			fatal("write error");
		outputname = NULL;
	}
	return 0;
}
