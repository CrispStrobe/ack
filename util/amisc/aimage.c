/*
 * Image layout shared by aout2bin, aout2hex and aout2uf2.
 *
 * See aimage.h for the contract.  The a.out format is read field by field
 * with explicit little-endian loads, the way aout2bin always did, so that a
 * host's struct padding never enters the picture (the file format's name
 * entry is 12 bytes, a host struct outname is larger).
 */
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "aimage.h"
#include "out.h"

unsigned long aimage_number(const char* tool, const char* s)
{
	char* end;
	unsigned long long v;

	while (isspace((unsigned char)*s))
		s++;
	errno = 0;
	v = strtoull(s, &end, 0);
	if (s == end || *s == '-' || *end != 0 || errno == ERANGE || v > UINT32_MAX) {
		fprintf(stderr, "%s: bad number '%s'\n", tool, s);
		exit(1);
	}
	return (unsigned long)v;
}

static unsigned long rd16(const unsigned char* p)
{
	return (unsigned long)p[0] | ((unsigned long)p[1] << 8);
}

static uint32_t rd32(const unsigned char* p)
{
	return (uint32_t)p[0] | ((uint32_t)p[1] << 8)
		| ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int aimage_fail(char* err, size_t errlen, const char* fmt, ...)
{
	va_list ap;

	if (err && errlen) {
		va_start(ap, fmt);
		vsnprintf(err, errlen, fmt, ap);
		va_end(ap);
	}
	return -1;
}

static unsigned char* slurp(const char* path, size_t* lenp, char* err,
			    size_t errlen)
{
	FILE* f = fopen(path, "rb");
	unsigned char* buf;
	long len;

	if (!f) {
		aimage_fail(err, errlen, "%s: cannot open", path);
		return NULL;
	}
	if (fseek(f, 0, SEEK_END) != 0 || (len = ftell(f)) < 0
	    || fseek(f, 0, SEEK_SET) != 0) {
		fclose(f);
		aimage_fail(err, errlen, "%s: cannot seek", path);
		return NULL;
	}
	buf = malloc((size_t)len ? (size_t)len : 1);
	if (!buf) {
		fclose(f);
		aimage_fail(err, errlen, "out of memory");
		return NULL;
	}
	if (fread(buf, 1, (size_t)len, f) != (size_t)len) {
		free(buf);
		fclose(f);
		aimage_fail(err, errlen, "%s: cannot read", path);
		return NULL;
	}
	fclose(f);
	*lenp = (size_t)len;
	return buf;
}

/* All 32 bits of the target address are significant, even on long32. */
static int64_t find_symbol(const unsigned char* file, size_t flen,
			unsigned long nname, size_t nameoff,
			size_t charoff, unsigned long nchar,
			const char* name)
{
	unsigned long i;
	size_t want = strlen(name);

	for (i = 0; i < nname; i++) {
		const unsigned char* np = file + nameoff + i * SZ_NAME;
		unsigned long off;
		const unsigned char* s;

		if (nameoff + (i + 1) * SZ_NAME > flen)
			return -1;
		off = rd32(np);
		if (off < charoff || off >= charoff + nchar)
			continue;
		if (charoff + nchar > flen)
			continue;
		s = file + off;
		if ((size_t)(file + charoff + nchar - s) <= want)
			continue;
		if (memcmp(s, name, want) == 0 && s[want] == 0)
			return rd32(np + 8);
	}
	return -1;
}

struct place {
	unsigned long dest;
	unsigned long src;	/* offset in the a.out */
	unsigned long len;	/* bytes after this placement ends */
	unsigned long srclen;	/* bytes actually read from the file */
	int boot;
};

static int cmp_place(const void* a, const void* b)
{
	unsigned long x = ((const struct place*)a)->dest;
	unsigned long y = ((const struct place*)b)->dest;

	return x < y ? -1 : x > y ? 1 : 0;
}

int aimage_load(const char* outfile, unsigned long base, const char* boot2,
		int rom_data, struct aimage* img, char* err, size_t errlen)
{
	unsigned char* file;
	size_t flen;
	unsigned long nsect, nrelo, nname, nemit, nchar;
	unsigned long sectoff = SZ_HEAD;
	uint64_t emitoff, emitend, nameoff, charoff;
	unsigned long i;
	unsigned long endrom = 0;
	struct place pl[MAXSECT + 1];
	int npl = 0;
	uint64_t high, ilen;
	unsigned char* boot = NULL;
	size_t bootlen = 0;

	file = slurp(outfile, &flen, err, errlen);
	if (!file)
		return -1;
	if (flen < SZ_HEAD || rd16(file) != O_MAGIC) {
		free(file);
		return aimage_fail(err, errlen, "%s: not an ack.out file",
				   outfile);
	}
	if (rd16(file + 2) == O_STAMP_WIDE || (rd16(file + 4) & HF_WIDE)) {
		free(file);
		return aimage_fail(err, errlen, "%s: wide object not supported", outfile);
	}
	nsect = rd16(file + 6);
	nrelo = rd16(file + 8);
	nname = rd16(file + 10);
	nemit = rd32(file + 12);
	nchar = rd32(file + 16);
	if (nsect > MAXSECT) {
		free(file);
		return aimage_fail(err, errlen, "%s: too many sections",
				   outfile);
	}
	/* Check the complete extent before converting to a host offset. */
	emitoff = (uint64_t)sectoff + nsect * SZ_SECT;
	emitend = emitoff + nemit;
	nameoff = emitend + nrelo * SZ_RELO;
	charoff = nameoff + nname * SZ_NAME;
	if (charoff + nchar > flen) {
		free(file);
		return aimage_fail(err, errlen, "%s: truncated", outfile);
	}
	if (rom_data) {
		int64_t v = find_symbol(file, flen, nname, (size_t)nameoff,
					(size_t)charoff, nchar, "endrom");

		if (v < 0) {
			free(file);
			return aimage_fail(err, errlen,
					   "%s: no endrom symbol (is libend linked?)",
					   outfile);
		}
		endrom = (unsigned long)v;
	}

	if (boot2) {
		boot = slurp(boot2, &bootlen, err, errlen);
		if (!boot) {
			free(file);
			return -1;
		}
		if (bootlen != 256) {
			free(boot);
			free(file);
			return aimage_fail(err, errlen,
					   "%s: %lu bytes, an RP2040 boot2 block is 256",
					   boot2, (unsigned long)bootlen);
		}
		pl[npl].dest = base;
		pl[npl].src = 0;
		pl[npl].len = 256;
		pl[npl].srclen = 0;
		pl[npl].boot = 1;
		npl++;
	}

	for (i = 0; i < nsect; i++) {
		const unsigned char* sp = file + sectoff + i * SZ_SECT;
		unsigned long sbase = rd32(sp);
		unsigned long ssize = rd32(sp + 4);
		unsigned long foff = rd32(sp + 8);
		unsigned long sflen = rd32(sp + 12);
		uint64_t fend = (uint64_t)foff + sflen;

		if (sflen && fend > flen) {
			free(boot);
			free(file);
			return aimage_fail(err, errlen,
					   "%s: section %lu past end of file",
					   outfile, i);
		}
		/* Only emitted bytes belong to sections, never the header,
		 * relocations, symbols or strings. */
		if (sflen > ssize || (sflen && (foff < emitoff || fend > emitend))) {
			free(boot);
			free(file);
			return aimage_fail(err, errlen,
					   "%s: invalid section %lu file layout", outfile, i);
		}
		/* Uninitialised storage extends a flat image only. */
		if (ssize == 0 || (rom_data && sflen == 0))
			continue;
		if (rom_data) {
			/* The ROMable layout: 0 (.text) and 1 (.rom)
			 * execute in place, 2 (.data) rides behind them
			 * and the startup copies it; everything else
			 * (.bss's zeroes) is cleared by that startup. */
			if (i == 2) {
				pl[npl].dest = endrom;
				pl[npl].len = sflen;
			} else if (i == 0 || i == 1) {
				pl[npl].dest = sbase;
				pl[npl].len = sflen;
			} else {
				continue;
			}
		} else {
			/* A flat load image from the first section:
			 * zero-initialised tails have to be written out
			 * because a loader writes bytes only. */
			pl[npl].dest = sbase;
			pl[npl].len = ssize;
		}
		pl[npl].src = foff;
		pl[npl].srclen = sflen;
		pl[npl].boot = 0;
		npl++;
	}
	if (npl == 0) {
		free(boot);
		free(file);
		return aimage_fail(err, errlen, "%s: nothing to emit", outfile);
	}

	for (i = 0; i < (unsigned long)npl; i++) {
		/* The exclusive end may be 2^32. No byte may lie there. */
		if ((uint64_t)pl[i].dest + pl[i].len > (UINT64_C(1) << 32)) {
			free(boot);
			free(file);
			return aimage_fail(err, errlen,
					   "%s: image exceeds 32-bit addresses", outfile);
		}
		if (pl[i].dest < base) {
			free(boot);
			free(file);
			return aimage_fail(err, errlen,
					   "%s: section at 0x%lx is below the image base 0x%lx",
					   outfile, pl[i].dest, base);
		}
	}
	qsort(pl, (size_t)npl, sizeof(pl[0]), cmp_place);
	for (i = 1; i < (unsigned long)npl; i++) {
		if ((uint64_t)pl[i - 1].dest + pl[i - 1].len > pl[i].dest) {
			free(boot);
			free(file);
			return aimage_fail(err, errlen,
					   "%s: layout overlaps at 0x%lx (check --rom-data / the section bases)",
					   outfile, pl[i].dest);
		}
	}
	high = (uint64_t)pl[npl - 1].dest + pl[npl - 1].len;
	ilen = high - base;
	if (ilen > ULONG_MAX || ilen > SIZE_MAX) {
		free(boot);
		free(file);
		return aimage_fail(err, errlen, "image too large for host");
	}
	img->base = base;
	img->len = (unsigned long)ilen;
	img->bytes = calloc(1, (size_t)ilen);
	if (!img->bytes) {
		free(boot);
		free(file);
		return aimage_fail(err, errlen, "out of memory");
	}
	for (i = 0; i < (unsigned long)npl; i++) {
		unsigned long d = pl[i].dest - base;

		if (pl[i].boot) {
			memcpy(img->bytes + d, boot, 256);
		} else if (pl[i].srclen) {
			memcpy(img->bytes + d, file + pl[i].src, pl[i].srclen);
		}
	}
	free(boot);
	free(file);
	return 0;
}
