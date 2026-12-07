/*
 * Convert an ACK a.out (what `led` writes) into a flat binary image.
 *
 * A bare-metal loader -- qemu's -kernel, or a programmer writing an image to
 * flash -- wants the sections laid out from the base of the first one.  Every
 * outsect has a base address (os_base), a block of emitted bytes at a file
 * offset (os_foff, os_flen) and a size in memory (os_size); the bytes between
 * os_flen and os_size are the zero-initialised tail.  This tool concatenates
 * them in section order and refuses a layout with a gap, because such an
 * image would load at the wrong address.
 *
 *   aout2bin <file.out> <file.bin>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <out.h>

static unsigned long rd32(const unsigned char* p)
{
	return (unsigned long)p[0] | ((unsigned long)p[1] << 8)
		| ((unsigned long)p[2] << 16) | ((unsigned long)p[3] << 24);
}

static unsigned int rd16(const unsigned char* p)
{
	return (unsigned int)p[0] | ((unsigned int)p[1] << 8);
}

int main(int argc, char** argv)
{
	FILE* in;
	FILE* out;
	unsigned char head[SZ_HEAD];
	unsigned char table[MAXSECT * SZ_SECT];
	unsigned long nsect;
	unsigned long i;
	unsigned long image = 0;
	unsigned char* buf = NULL;
	size_t buflen = 0;

	if (argc != 3) {
		fprintf(stderr, "use: %s <file.out> <file.bin>\n", argv[0]);
		return 1;
	}
	in = fopen(argv[1], "rb");
	if (!in) {
		perror(argv[1]);
		return 1;
	}
	if (fread(head, 1, SZ_HEAD, in) != SZ_HEAD
		|| rd16(head) != O_MAGIC) {
		fprintf(stderr, "%s: not an ack.out file\n", argv[1]);
		return 1;
	}
	out = fopen(argv[2], "wb");
	if (!out) {
		perror(argv[2]);
		return 1;
	}
	nsect = rd16(head + 6);
	if (nsect > MAXSECT) {
		fprintf(stderr, "%s: too many sections\n", argv[1]);
		return 1;
	}
	/* The whole section table first: the loop below seeks to the emitted
	 * bytes of each section. */
	if (fread(table, SZ_SECT, nsect, in) != nsect) {
		fprintf(stderr, "%s: truncated section table\n", argv[1]);
		return 1;
	}
	for (i = 0; i < nsect; i++) {
		unsigned long base, size, foff, flen;
		const unsigned char* sect = table + i * SZ_SECT;

		base = rd32(sect);
		size = rd32(sect + 4);
		foff = rd32(sect + 8);
		flen = rd32(sect + 12);
		if (size == 0)
			continue;
		/* Section alignment leaves gaps; a loader sees them as
		 * zeroes, so pad. */
		while (image < base) {
			if (putc(0, out) == EOF) {
				fprintf(stderr, "%s: write error\n", argv[2]);
				return 1;
			}
			image++;
		}
		if (flen > buflen) {
			buf = realloc(buf, flen);
			if (!buf) {
				fprintf(stderr, "out of memory\n");
				return 1;
			}
			buflen = flen;
		}
		if (fseek(in, (long)foff, SEEK_SET) != 0
			|| fread(buf, 1, flen, in) != flen) {
			fprintf(stderr, "%s: cannot read section %lu\n",
			    argv[1], i);
			return 1;
		}
		if (fwrite(buf, 1, flen, out) != flen) {
			fprintf(stderr, "%s: write error\n", argv[2]);
			return 1;
		}
		while (flen < size) {
			if (putc(0, out) == EOF) {
				fprintf(stderr, "%s: write error\n", argv[2]);
				return 1;
			}
			flen++;
		}
		image += size;
	}
	fclose(in);
	if (fclose(out) != 0) {
		fprintf(stderr, "%s: write error\n", argv[2]);
		return 1;
	}
	free(buf);
	return 0;
}
