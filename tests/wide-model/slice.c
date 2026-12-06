/*
 * Wide-model vertical slice (PLAN P2-3 / W64-2, milestone M3).
 *
 * A C program that keeps exact 64-bit values in `unsigned long long` and
 * does pointer arithmetic, built for the *existing* EM44 path with the
 * current 32-bit pointer model (mes 2,4,4). It is deliberately written to
 * stay inside what the EM44 runtime implements today:
 *
 *   supported  : 8-byte constants (ldc), long long locals (sdl/ldl 8),
 *                adi/sbi/ngi 8, slu/sru/sri 8, and/cm 8, cmi/cmu 8,
 *                byte-wise memory round trips, 4-byte pointer arithmetic
 *   unsupported: MLI/DVI/RMI 8 and SLI 8 (traps), CII 8<->4 (traps),
 *                printf("%lld") (formats as "ld")
 *
 * so the program never multiplies/divides a 64-bit value, never narrows one
 * with a cast, and formats it byte by byte. The expected stdout is computed
 * independently in Python by tests/wide-model/run.py.
 *
 * Exit status: 0 = every check passed, otherwise the number of the first
 * failing check (1..15).
 */
#include <stdio.h>
#include <string.h>

#define SIGN_LIMIT 0x100000000LL

int main(void)
{
	unsigned long long a, b;
	long long s;
	int data[8];
	int *p, *q;
	unsigned char bytes[8];
	int i, bad = 0;

	/* 1. exact 64-bit constant, addition, subtraction */
	b = 0x0123456789ABCDEFULL;
	b = b + 0x0123456789ABCDEFULL;
	if (b != 0x02468ACF13579BDEULL)
		bad = 1;
	b = b - b;
	b = b + 0x0123456789ABCDEFULL;
	if (b != 0x0123456789ABCDEFULL && bad == 0)
		bad = 2;

	/* 2. 64-bit mask, logical right shift, logical left shift */
	a = 0xFEDCBA9876543210ULL;
	a = a & 0xFFFFFFFF00000000ULL;
	if (a != 0xFEDCBA9800000000ULL && bad == 0)
		bad = 3;
	a = a >> 32;
	if (a != 0xFEDCBA98ULL && bad == 0)
		bad = 4;
	a = a << 4;
	if (a != 0xFEDCBA980ULL && bad == 0)
		bad = 5;

	/* 3. a 4-byte constant widened to 8 without a narrowing cast */
	s = (long long)0x7FFFFFFF;
	s = s + s;
	if (s != 0xFFFFFFFELL && bad == 0)
		bad = 6;

	/* 4. 64-bit comparisons against a value above 2^32 and against zero */
	if (!(s < SIGN_LIMIT) && bad == 0)
		bad = 7;
	if (s < 0 && bad == 0)
		bad = 8;

	/* 5. the value survives a byte-wise round trip through memory */
	b = 0x0102030405060708ULL;
	memcpy(bytes, &b, 8);
	for (i = 0; i < 8; i++)
		if (bytes[i] != (unsigned char)(8 - i) && bad == 0)
			bad = 9;
	memcpy(&b, bytes, 8);
	if (b != 0x0102030405060708ULL && bad == 0)
		bad = 10;

	/* 6. pointer arithmetic is the current 4-byte model, not a wider one */
	for (i = 0; i < 8; i++)
		data[i] = i * 3;
	p = &data[0];
	q = p + 5;
	if (q - p != 5 && bad == 0)
		bad = 11;
	if (*q != 15 && bad == 0)
		bad = 12;
	if ((char *)q - (char *)p != 5 * (int)sizeof(int) && bad == 0)
		bad = 13;

	/* 7. report the data model actually selected by the descriptor */
	if (sizeof(int) != 4 || sizeof(long) != 4 || sizeof(long long) != 8 ||
	    sizeof(void *) != 4)
		bad = 14;
	printf("model: int=%d long=%d llong=%d ptr=%d\n",
	       (int)sizeof(int), (int)sizeof(long), (int)sizeof(long long),
	       (int)sizeof(void *));

	/* 8. a 64-bit hash, printed byte by byte (no 8->4 narrowing) */
	b = 0x0123456789ABCDEFULL;
	b = b ^ (b << 13);
	b = b ^ (b >> 7);
	b = b ^ (b << 17);
	memcpy(bytes, &b, 8);
	printf("mix:");
	for (i = 7; i >= 0; i--)
		printf("%02x", bytes[i]);
	printf("\n");

	printf("bad=%d\n", bad);
	return bad;
}
