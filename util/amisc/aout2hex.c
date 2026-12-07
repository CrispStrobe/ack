/*
 * Convert an ACK a.out into an Intel HEX file.
 *
 * Records are 16 data bytes (`:LLAAAATT...CC`), with a type-04 extended
 * linear address record whenever the upper 16 address bits change and a
 * type-01 end-of-file record at the end.  The checksum of every record is
 * the two's complement of the sum of its bytes, as the format requires.
 *
 * The layout options are aout2uf2's: -b base, -B boot2, -r (ROM data).  See
 * aimage.h.
 *
 *   aout2hex [-b base] [-B boot2] [-r] <file.out> <file.hex>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "aimage.h"

static unsigned long number(const char* s)
{
	char* end;
	unsigned long v = strtoul(s, &end, 0);

	if (*s == 0 || *end != 0) {
		fprintf(stderr, "aout2hex: bad number '%s'\n", s);
		exit(1);
	}
	return v;
}

static int record(FILE* out, unsigned long addr, unsigned long type,
		  const unsigned char* data, unsigned long len)
{
	unsigned long i;
	unsigned int sum = (unsigned int)len + (unsigned int)(addr >> 8)
		+ (unsigned int)(addr & 0xff) + (unsigned int)type;

	fprintf(out, ":%02lX%04lX%02lX", len, addr & 0xffff, type);
	for (i = 0; i < len; i++) {
		fprintf(out, "%02X", data[i]);
		sum += data[i];
	}
	fprintf(out, "%02X\n", (unsigned int)(0x100 - (sum & 0xff)) & 0xff);
	return ferror(out) ? -1 : 0;
}

int main(int argc, char** argv)
{
	unsigned long base = 0x10000000UL;
	const char* boot2 = NULL;
	int rom_data = 0;
	struct aimage img;
	char err[512];
	const char* in;
	const char* outpath;
	FILE* out;
	unsigned long off;
	unsigned long upper = ~0UL;

	argv++;
	while (*argv && **argv == '-') {
		const char* a = *argv++;

		if (strcmp(a, "-b") == 0 && *argv) {
			base = number(*argv++);
		} else if (strcmp(a, "-B") == 0 && *argv) {
			boot2 = *argv++;
		} else if (strcmp(a, "-r") == 0) {
			rom_data = 1;
		} else {
			fprintf(stderr, "use: %s [-b base] [-B boot2] [-r] "
				"<file.out> <file.hex>\n", argv[-1]);
			return 1;
		}
	}
	if (!argv[0] || !argv[1] || argv[2]) {
		fprintf(stderr, "use: aout2hex [-b base] [-B boot2] [-r] "
			"<file.out> <file.hex>\n");
		return 1;
	}
	in = argv[0];
	outpath = argv[1];

	if (aimage_load(in, base, boot2, rom_data, &img, err, sizeof err) != 0) {
		fprintf(stderr, "aout2hex: %s\n", err);
		return 1;
	}
	out = fopen(outpath, "w");
	if (!out) {
		perror(outpath);
		free(img.bytes);
		return 1;
	}
	for (off = 0; off < img.len; off += 16) {
		unsigned long addr = img.base + off;
		unsigned long n = img.len - off < 16 ? img.len - off : 16;
		unsigned long up = addr >> 16;

		if (up != upper) {
			unsigned char ext[2];

			ext[0] = (unsigned char)(up >> 8);
			ext[1] = (unsigned char)up;
			if (record(out, 0, 0x04, ext, 2) != 0)
				goto writeerr;
			upper = up;
		}
		if (record(out, addr, 0x00, img.bytes + off, n) != 0)
			goto writeerr;
	}
	if (record(out, 0, 0x01, NULL, 0) != 0)
		goto writeerr;
	if (fclose(out) != 0) {
		perror(outpath);
		free(img.bytes);
		return 1;
	}
	fprintf(stderr, "%s: %lu bytes from 0x%lx\n", outpath, img.len, img.base);
	free(img.bytes);
	return 0;

writeerr:
	perror(outpath);
	fclose(out);
	free(img.bytes);
	return 1;
}
