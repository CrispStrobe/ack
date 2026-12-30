/* Compact EM operands shared by the CG and NCG backends. */
#ifndef ACK_PROTO_COMPACT_H
#define ACK_PROTO_COMPACT_H

#include <em_initializer.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Input can fail before the output stream is open. */
static void input_error(const char *message)
{
	fprintf(stderr, "Error: %s\n", message);
	exit(EXIT_FAILURE);
}

/* Only an instruction boundary permits EOF. */
static int operand_byte(FILE *input)
{
	int c = getc(input);
	if (c == EOF)
		input_error("unexpected EOF in compact EM");
	return c;
}

/* Signed little-endian 16- or 32-bit operand. Sign-extend the high
 * byte before multiplying so the result fits even a 32-bit long. */
static long operand_int(FILE *input, int bytes)
{
	long value = 0, scale = 1;
	int high;

	while (--bytes > 0) {
		value += operand_byte(input) * scale;
		scale *= 256;
	}
	high = operand_byte(input);
	if (high >= 128)
		high -= 256;
	return value + high * scale;
}

/* Express all 32 bits as a signed decimal operand on every host. */
static long signed_word32(uint32_t bits)
{
	if (bits <= INT32_MAX)
		return (long)bits;
	return -1L - (long)(UINT32_MAX - bits);
}

/* The top byte can set the sign bit. Shift in an unsigned carrier. */
static inline long pack_word32(long current, long value, unsigned shift)
{
	return signed_word32((uint32_t)current | ((uint32_t)value << shift));
}

static long integer_initializer(char *text, int length, long size, bool is_unsigned)
{
	uint64_t bits;
	if (size != 1 && size != 2 && size != 4 && size != 8)
		input_error("bad integer initializer size");
	enum em_decimal_status status = em_decimal(text, length, (int)size, is_unsigned, false, &bits);
	if (status != EM_DECIMAL_OK)
		input_error(status == EM_DECIMAL_RANGE ? "integer initializer out of range"
		                                      : "invalid integer initializer");

	/* Multiword emitters can use the spelling directly. A leading zero
	 * would select octal in the assembler. Eight-byte constants travel
	 * only as text and must never pass through a host long. */
	int prefix = text[0] == '-';
	int first = prefix || text[0] == '+';
	while (first + 1 < length && text[first] == '0')
		first++;
	if (first > prefix)
		memmove(text + prefix, text + first, (size_t)(length - first) + 1);
	if (size == 8)
		return 0;
	return signed_word32((uint32_t)bits);
}

#endif
