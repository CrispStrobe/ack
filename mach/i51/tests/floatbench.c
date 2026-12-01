/* A floating-point workload (I51-PLAN M3.10): a polynomial (Horner),
 * Newton square roots (division), a 3x3 matrix product and int/float
 * conversions. Every result is folded into a checksum, computed on the
 * host in IEEE-754 binary32; scripts/i51-sweep.py compares size and
 * cycles with SDCC. */
#include "test.h"

typedef union { float f; uint32_t u; } fu;

static uint32_t h;

static void mix(float f)
{
	fu x;
	x.f = f;
	h ^= x.u;
	h = (h << 1) | (h >> 31);
}

float coef[6] = { 1.0f, -0.5f, 0.041666668f, -0.0013888889f, 2.4801587e-05f, -2.7557319e-07f };
float m[3][3], n[3][3];

static float poly(float x)
{
	float x2 = x * x;
	float r = coef[5];
	int i;
	for (i = 4; i >= 0; i--)
		r = r * x2 + coef[i];
	return r;
}

static float nsqrt(float a)
{
	float x = a > 1 ? a / 2 : 1;
	int i;
	for (i = 0; i < 8; i++)
		x = 0.5f * (x + a / x);
	return x;
}

int main(void)
{
	int i, j, k;
	long acc = 0;
	float s;

	for (i = 0; i < 32; i++)
		mix(poly(i * 0.1f));
	for (i = 1; i <= 16; i++)
		mix(nsqrt(i * 3.7f));
	for (i = 0; i < 3; i++)
		for (j = 0; j < 3; j++)
		{
			m[i][j] = (i * 3 + j + 1) * 0.25f;
			n[i][j] = (i - j) * 1.5f + 0.125f;
		}
	for (i = 0; i < 3; i++)
		for (j = 0; j < 3; j++)
		{
			s = 0;
			for (k = 0; k < 3; k++)
				s += m[i][k] * n[k][j];
			mix(s);
		}
	for (i = 0; i < 64; i++)
		acc += (long)((float)(i * 1000L) * 1.37f);
	h ^= acc;
	ASSERT(acc == 2761920L);
	ASSERT(h == 0x6974F5CAUL);
	finished();
	return 0;
}
