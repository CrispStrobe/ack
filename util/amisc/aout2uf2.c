/*
 * Convert an ACK a.out into a UF2 file (Microsoft's USB Flashing Format).
 *
 * Every 512-byte block carries up to 256 bytes of payload for a 256-byte
 * window of the target's address space, so a block is:
 *
 *   0   magicStart0  0x0A324655
 *   4   magicStart1  0x9E5D5157
 *   8   flags        0x00002000 (the familyID field is meaningful)
 *   12  targetAddr   address of the first payload byte
 *   16  payloadSize  256 (the last block is zero-padded)
 *   20  blockNo
 *   24  numBlocks
 *   28  fileSize     here: the familyID, because bit 13 is set
 *   32  data[256]
 *   288 padding to 508 zero bytes
 *   508 magicEnd     0x0AB16F30
 *
 * With no flags the image is just the sections at their linked addresses.
 * For an RP2040 the two flags that matter are --boot2 (the 256-byte second
 * stage, already checksummed, placed at the flash base) and --rom-data (put
 * .data's initial bytes behind the code in flash, where the startup copies
 * them from; see plat/rp2040/boot.s).
 *
 *   aout2uf2 [-b base] [-B boot2] [-r] [-f family] <file.out> <file.uf2>
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "aimage.h"

static void put32(unsigned char* p, unsigned long v)
{
	p[0] = (unsigned char)v;
	p[1] = (unsigned char)(v >> 8);
	p[2] = (unsigned char)(v >> 16);
	p[3] = (unsigned char)(v >> 24);
}

int main(int argc, char** argv)
{
	unsigned long base = 0x10000000UL;
	unsigned long family = UF2_FAMILY_RP2040;
	const char* boot2 = NULL;
	int rom_data = 0;
	struct aimage img;
	char err[512];
	const char* in;
	const char* outpath;
	FILE* out;
	unsigned long blocks, b;
	unsigned char block[512];

	(void)argc;
	argv++;
	while (*argv && **argv == '-') {
		const char* a = *argv++;

		if (strcmp(a, "-b") == 0 && *argv) {
			base = aimage_number("aout2uf2", *argv++);
		} else if (strcmp(a, "-B") == 0 && *argv) {
			boot2 = *argv++;
		} else if (strcmp(a, "-r") == 0) {
			rom_data = 1;
		} else if (strcmp(a, "-f") == 0 && *argv) {
			family = aimage_number("aout2uf2", *argv++);
		} else {
			fprintf(stderr, "use: %s [-b base] [-B boot2] [-r] "
				"[-f family] <file.out> <file.uf2>\n", argv[-1]);
			return 1;
		}
	}
	if (!argv[0] || !argv[1] || argv[2]) {
		fprintf(stderr, "use: aout2uf2 [-b base] [-B boot2] [-r] "
			"[-f family] <file.out> <file.uf2>\n");
		return 1;
	}
	in = argv[0];
	outpath = argv[1];

	if (aimage_load(in, base, boot2, rom_data, &img, err, sizeof err) != 0) {
		fprintf(stderr, "aout2uf2: %s\n", err);
		return 1;
	}
	if (boot2 && img.len >= 8) {
		/* A UF2 alone cannot be checked by the bootrom, but a header
		 * with an even reset vector or a stack pointer outside SRAM
		 * is never a valid Pico image. */
		unsigned long sp = (unsigned long)img.bytes[0]
			| ((unsigned long)img.bytes[1] << 8)
			| ((unsigned long)img.bytes[2] << 16)
			| ((unsigned long)img.bytes[3] << 24);
		unsigned long pc = (unsigned long)img.bytes[4]
			| ((unsigned long)img.bytes[5] << 8)
			| ((unsigned long)img.bytes[6] << 16)
			| ((unsigned long)img.bytes[7] << 24);

		if ((sp & 0xfff00000UL) != 0x20000000UL || !(pc & 1)) {
			fprintf(stderr, "aout2uf2: %s: boot2 header SP 0x%lx / "
				"reset 0x%lx is not an RP2040 image\n",
				boot2, sp, pc);
			free(img.bytes);
			return 1;
		}
	}

	blocks = img.len / 256 + (img.len % 256 != 0);
	/* Each UF2 block writes the padding as well as the image bytes. */
	if (img.base + (uint64_t)blocks * 256 > (UINT64_C(1) << 32)) {
		fprintf(stderr, "aout2uf2: padded image exceeds 32-bit addresses\n");
		free(img.bytes);
		return 1;
	}
	if (blocks == 0) {
		fprintf(stderr, "aout2uf2: empty image\n");
		free(img.bytes);
		return 1;
	}
	out = fopen(outpath, "wb");
	if (!out) {
		perror(outpath);
		free(img.bytes);
		return 1;
	}
	for (b = 0; b < blocks; b++) {
		unsigned long off = b * 256;
		unsigned long n = img.len - off < 256 ? img.len - off : 256;

		memset(block, 0, sizeof block);
		put32(block + 0, UF2_MAGIC0);
		put32(block + 4, UF2_MAGIC1);
		put32(block + 8, UF2_FLAG_FAMILY_ID);
		put32(block + 12, img.base + off);
		put32(block + 16, 256);
		put32(block + 20, b);
		put32(block + 24, blocks);
		put32(block + 28, family);
		memcpy(block + 32, img.bytes + off, n);
		put32(block + 508, UF2_MAGIC_END);
		if (fwrite(block, 1, sizeof block, out) != sizeof block) {
			perror(outpath);
			fclose(out);
			free(img.bytes);
			return 1;
		}
	}
	if (fclose(out) != 0) {
		perror(outpath);
		free(img.bytes);
		return 1;
	}
	fprintf(stderr, "%s: %lu bytes from 0x%lx in %lu UF2 blocks, family 0x%08lx\n",
	       outpath, img.len, img.base, blocks, family);
	free(img.bytes);
	return 0;
}
