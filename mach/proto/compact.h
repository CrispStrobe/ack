/* Compact EM operands shared by the CG and NCG backends. */
#ifndef ACK_PROTO_COMPACT_H
#define ACK_PROTO_COMPACT_H

#include <stdio.h>
#include <stdlib.h>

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

#endif
