/*
 * Convert an ACK a.out (what `led` writes) into a flat binary image.
 *
 * A bare-metal loader -- qemu's -kernel, a UF2 programmer, or a programmer
 * writing an image to flash -- wants the sections laid out from the base of
 * the first one.  Every outsect has a base address (os_base), a block of
 * emitted bytes at a file offset (os_foff, os_flen) and a size in memory
 * (os_size); the bytes between os_flen and os_size are the zero-initialised
 * tail, which a flat image has to carry as zeroes because a loader writes
 * bytes, not "clear this range".
 *
 * Options (see aimage.h):
 *   -b <base>    address of image byte 0 (default 0)
 *   -B <boot2>   256-byte second-stage blob placed at base (RP2040)
 *   -r           ROMable layout: .text/.rom in place, .data's initial bytes
 *                behind them at `endrom`, .bss not written
 *
 *   aout2bin [-b base] [-B boot2] [-r] <file.out> <file.bin>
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
		fprintf(stderr, "aout2bin: bad number '%s'\n", s);
		exit(1);
	}
	return v;
}

int main(int argc, char** argv)
{
	unsigned long base = 0;
	const char* boot2 = NULL;
	int rom_data = 0;
	struct aimage img;
	char err[512];
	const char* in;
	const char* outpath;
	FILE* out;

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
				"<file.out> <file.bin>\n", argv[-1]);
			return 1;
		}
	}
	if (!argv[0] || !argv[1] || argv[2]) {
		fprintf(stderr, "use: aout2bin [-b base] [-B boot2] [-r] "
			"<file.out> <file.bin>\n");
		return 1;
	}
	in = argv[0];
	outpath = argv[1];

	if (aimage_load(in, base, boot2, rom_data, &img, err, sizeof err) != 0) {
		fprintf(stderr, "aout2bin: %s\n", err);
		return 1;
	}
	out = fopen(outpath, "wb");
	if (!out) {
		perror(outpath);
		free(img.bytes);
		return 1;
	}
	if (fwrite(img.bytes, 1, img.len, out) != img.len) {
		perror(outpath);
		fclose(out);
		free(img.bytes);
		return 1;
	}
	if (fclose(out) != 0) {
		perror(outpath);
		free(img.bytes);
		return 1;
	}
	fprintf(stderr, "%s: %lu bytes from 0x%lx\n", outpath, img.len, img.base);
	free(img.bytes);
	return 0;
}
