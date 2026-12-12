/* Bounded little-endian pointer-slot bits, independent of the VM layout. */
#ifndef PTRSLOT_H_
#define PTRSLOT_H_

#include <limits.h>
#include <stddef.h>
#include <stdint.h>

#if CHAR_BIT != 8
#error "EM pointer slots require 8-bit host bytes"
#endif

/* offset is the low-byte index in an array of extent bytes. Successive
 * guest bytes advance by stride (+1 in data, -1 in the descending stack).
 * Validate the whole span before touching either the array or the result. */
static inline int ptrslot_fits(size_t extent, size_t offset, size_t width, int stride)
{
	if ((width != 2 && width != 4 && width != 8) || offset >= extent)
		return 0;
	if (stride == 1)
		return width <= extent - offset;
	return stride == -1 && width - 1 <= offset;
}

static inline int ptrslot_load(const unsigned char* base, size_t extent, size_t offset,
    size_t width, int stride, uint64_t* value)
{
	uint64_t bits = 0;
	if (!ptrslot_fits(extent, offset, width, stride))
		return 0;
	for (size_t i = 0; i < width; i++)
	{
		size_t index = stride == 1 ? offset + i : offset - i;
		bits |= (uint64_t)base[index] << (8 * i);
	}
	*value = bits;
	return 1;
}

/* Encode the low width bytes; callers requiring an exact fit must check
 * representability separately. A refused store leaves the array unchanged. */
static inline int ptrslot_store(unsigned char* base, size_t extent, size_t offset,
    size_t width, int stride, uint64_t bits)
{
	if (!ptrslot_fits(extent, offset, width, stride))
		return 0;
	for (size_t i = 0; i < width; i++)
	{
		size_t index = stride == 1 ? offset + i : offset - i;
		base[index] = (unsigned char)(bits >> (8 * i));
	}
	return 1;
}

#endif /* PTRSLOT_H_ */
