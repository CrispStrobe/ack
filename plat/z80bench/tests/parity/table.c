/* Constant tables read through CODE_READ8/16: in code memory on the i51
 * platforms (I51-PLAN M3.7), ordinary const data elsewhere. */
#include "bench.h"

static CODE_TABLE(unsigned char, wave)[64] = {
	128, 140, 152, 164, 176, 187, 198, 208, 217, 226, 233, 240, 245, 249, 252, 254,
	255, 254, 252, 249, 245, 240, 233, 226, 217, 208, 198, 187, 176, 164, 152, 140,
	128, 115, 103, 91, 79, 68, 57, 47, 38, 29, 22, 15, 10, 6, 3, 1,
	0, 1, 3, 6, 10, 15, 22, 29, 38, 47, 57, 68, 79, 91, 103, 115,
};

static CODE_TABLE(unsigned int, primes)[16] = {
	2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 1009,
};

int main(void)
{
	unsigned int i, sum = 0;

	for (i = 0; i < 64; i += 7)
		OUT(CODE_READ8(wave, i));
	for (i = 0; i < 16; i += 3)
		OUT16(CODE_READ16(primes, i));
	for (i = 0; i < 64; i++)
		sum = sum * 3 + CODE_READ8(wave, i);
	for (i = 0; i < 16; i++)
		sum += CODE_READ16(primes, i);
	OUT16(sum);
	return 0;
}
