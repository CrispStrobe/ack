/*
 * Build a flat, loadable image from an ACK a.out, for the bare-metal
 * platforms (qemu -kernel, a UF2 programmer, an Intel HEX loader).
 *
 * The pieces this shares between aout2bin, aout2hex and aout2uf2 are:
 *
 *   - reading the a.out header, section table and name table;
 *   - deciding where each section's emitted bytes go in the image;
 *   - the optional second-stage bootloader (RP2040 boot2) in front;
 *   - the optional relocation of .data's initial image into flash
 *     ("ROM data"), which a startup routine copies to RAM.
 *
 * Nothing here is platform-specific: the caller names the base address.
 */
#ifndef AIMAGE_H
#define AIMAGE_H

#include <stddef.h>

/* RP2040 UF2 constants (Microsoft's UF2 spec, RP2040 family id). */
#define UF2_MAGIC0 0x0A324655UL
#define UF2_MAGIC1 0x9E5D5157UL
#define UF2_MAGIC_END 0x0AB16F30UL
#define UF2_FLAG_FAMILY_ID 0x00002000UL
#define UF2_FAMILY_RP2040 0xe48bff56UL

struct aimage {
	unsigned long base;	/* address of bytes[0] */
	unsigned char* bytes;
	unsigned long len;
};

/* Parse a 32-bit address or UF2 family ID, or exit with a diagnostic. */
unsigned long aimage_number(const char* tool, const char* s);

/*
 * Load `outfile` and lay it out as an image starting at `base`.
 *
 * boot2:     a file placed verbatim at `base` (the RP2040 second stage,
 *            already padded and checksummed); NULL for none.  The first
 *            section of the a.out must then start at base+0x100.
 * rom_data:  place the emitted bytes of section 2 (.data) at the address of
 *            the symbol `endrom` instead of at the section's own base.  That
 *            is the ROMable layout: .data links into RAM, its initial image
 *            rides behind the code in flash, and the startup copies it.
 *
 * On failure returns -1 and writes a message into err (if err and errlen).
 * On success the caller owns img->bytes and must free() it.
 */
int aimage_load(const char* outfile, unsigned long base, const char* boot2,
		int rom_data, struct aimage* img, char* err, size_t errlen);

/* Write err (printf-style) and return -1, for aimage_load's callers. */
int aimage_fail(char* err, size_t errlen, const char* fmt, ...);

#endif
