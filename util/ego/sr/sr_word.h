/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#ifndef EGO_SR_WORD_H
#define EGO_SR_WORD_H

/* The matcher admits only 2- and 4-byte words, with shift distances in
 * [0, 8 * word_size). Form the recurrence modulo the EM word, then
 * encode the result as a signed LOC regardless of the host long width. */
static inline offset sr_word_increment(int word_size, int sign, offset iv_step,
    offset operand, bool shift)
{
	const int64_t modulus = INT64_C(1) << (8 * word_size);
	const uint32_t step = (uint32_t)sign * (uint32_t)iv_step;
	const uint32_t bits = shift ? step << operand : step * (uint32_t)operand;
	int64_t delta = bits & (modulus - 1);

	if (delta >= modulus / 2)
		delta -= modulus;
	return (offset)delta;
}

#endif
