#ifndef ACK_EM_INITIALIZER_H
#define ACK_EM_INITIALIZER_H

#include <stdbool.h>
#include <stdint.h>

enum em_decimal_status { EM_DECIMAL_OK, EM_DECIMAL_INVALID, EM_DECIMAL_RANGE };

/* Compact strings have explicit lengths, including any embedded NUL.
 * The C frontend uses positive ICON bit patterns for unsigned switch
 * keys. Only the loader's wide format requires a signed positive ICON. */
static inline enum em_decimal_status em_decimal(const char *text, int length,
    int size, bool is_unsigned, bool signed_icon, uint64_t *bits)
{
	uint64_t magnitude = 0, limit;
	bool negative = length > 0 && text[0] == '-';
	int pos = negative || (length > 0 && text[0] == '+');

	if (pos >= length || (negative && is_unsigned) || size < 1 || size > 8)
		return EM_DECIMAL_INVALID;

	limit = UINT64_MAX >> (64 - 8 * size);
	if (negative)
		limit = (limit >> 1) + 1;
	else if (signed_icon && !is_unsigned)
		limit >>= 1;
	for (; pos < length; pos++) {
		unsigned digit = (unsigned char)text[pos] - '0';
		if (digit > 9)
			return EM_DECIMAL_INVALID;
		if (magnitude > (limit - digit) / 10)
			return EM_DECIMAL_RANGE;
		magnitude = magnitude * 10 + digit;
	}
	*bits = negative ? UINT64_C(0) - magnitude : magnitude;
	return EM_DECIMAL_OK;
}

#endif
