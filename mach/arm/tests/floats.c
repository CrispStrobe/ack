/* Every operation on floating point numbers, with random bit patterns,
 * subnormal numbers, infinities and NaNs. The sums were made on a machine
 * with IEEE hardware: compile this with -DSHOW there to print them. With
 * -DNO_LONG_LONG the operations on 64-bit integers are left out, and
 * -DSHORT makes 200 steps of each kind for a slow simulator. */

typedef unsigned int word;		/* 32 bits */
#ifdef NO_LONG_LONG
union number { double d; float f; word w[2]; };
#else
union number { double d; float f; word w[2]; long long q; unsigned long long u; };
#endif

static word seed = 1, sum;

static word next(void)
{
	seed ^= seed << 13;
	seed ^= seed >> 17;
	seed ^= seed << 5;
	return seed;
}

static void add(word w)
{
	sum = (sum << 5 | sum >> 27) * 9 + w;
}

static void put8(double d)
{
	union number n;

	n.d = d;
	if ((n.w[1] << 1) + (n.w[0] != 0) > 0xFFE00000u) {
		n.w[0] = 0;		/* any NaN */
		n.w[1] = 0x7FF80000;
	}
	add(n.w[0]);
	add(n.w[1]);
}

static void put4(float f)
{
	union number n;

	n.f = f;
	add((n.w[0] << 1) > 0xFF000000u ? 0x7FC00000 : n.w[0]);
}

/* A double, or a float in the first word */
static union number any(int size, word near)
{
	union number n;
	word sign = next() & 0x80000000u, how = next() % 16, exponent;
	int bits = size == 8 ? 20 : 23, bias = size == 8 ? 1023 : 127;

	exponent = how == 0 ? 0 : how == 1 ? 2 * bias + 1 : how < 4 ? next() % (2 * bias + 2)
		: near != 0 && how < 10 ? near + next() % 5 - 2 : bias - 40 + next() % 80;
	n.w[0] = next();
	n.w[1] = next();
	if (next() % 3 == 0)
		n.w[0] = n.w[1] = 0;
	if (next() % 4 == 0)
		n.w[0] = ~0u;
	how = n.w[size == 8] & ((1u << bits) - 1);
	n.w[size == 8] = sign | (exponent & (2 * bias + 1)) << bits | how;
	return n;
}

/* The operation is the last thing that these do. */
double negative8(double a)
{
	return -a;
}

float negative4(float a)
{
	return -a;
}

double half8(double a)
{
	return negative8(a) / -2.0;
}

float half4(float a)
{
	return negative4(a) / -2.0f;
}

static void two8(int op, double a, double b)
{
	switch (op) {
	case 0: put8(a + b); break;
	case 1: put8(a - b); break;
	case 2: put8(a * b); break;
	case 3: put8(a / b); break;
	case 4:
		if (a == a && b == b)
			add((a < b) + 2 * (a <= b) + 4 * (a > b) + 8 * (a >= b) + 16 * (a == b));
		add(a != b);
		break;
	case 5: put4((float) a); break;
	case 6: put8(-a); put8(half8(a)); break;
	}
}

static void two4(int op, float a, float b)
{
	switch (op) {
	case 0: put4(a + b); break;
	case 1: put4(a - b); break;
	case 2: put4(a * b); break;
	case 3: put4(a / b); break;
	case 4:
		if (a == a && b == b)
			add((a < b) + 2 * (a <= b) + 4 * (a > b) + 8 * (a >= b) + 16 * (a == b));
		add(a != b);
		break;
	case 5: put8((double) a); break;
	case 6: put4(-a); put4(half4(a)); break;
	}
}

/* Integers to floating point, and back as far as they fit */
static void integers(int op)
{
	union number n;
	double d;
	float f;
	int s = next() % 64;

	n.w[0] = next();
	n.w[1] = next();
	if (s >= 32) {
		n.w[0] = n.w[1] >> (s - 32);
		n.w[1] = 0;
	} else if (s > 0) {
		n.w[0] = n.w[0] >> s | n.w[1] << (32 - s);
		n.w[1] >>= s;
	}
	if (next() % 2) {
		n.w[0] = ~n.w[0];
		n.w[1] = ~n.w[1];
	}
	switch (op) {
	case 0: put8((double) (int) n.w[0]); put4((float) (int) n.w[0]); break;
	case 1: put8((double) n.w[0]); put4((float) n.w[0]); break;
	case 4: d = (int) n.w[0]; d /= 3; f = d; add((int) d); add((int) f); break;
	case 5: d = n.w[0]; d /= 3; f = d; add((word) d); add((word) f); break;
#ifndef NO_LONG_LONG
	case 2: put8((double) n.q); put4((float) n.q); break;
	case 3: put8((double) n.u); put4((float) n.u); break;
	case 6:
		d = n.q; d /= 3; f = d;
		n.q = (long long) d; add(n.w[0]); add(n.w[1]);
		n.q = (long long) f; add(n.w[0]); add(n.w[1]);
		break;
	case 7:
		d = n.u; d /= 3; f = d;
		n.u = (unsigned long long) d; add(n.w[0]); add(n.w[1]);
		n.u = (unsigned long long) f; add(n.w[0]); add(n.w[1]);
		break;
#endif
	}
}

#ifdef SHORT
#define STEPS 200
static const word want[] = {
	0x4731A024, 0xDF089831, 0xA867B5EA, 0x49876636, 0x9E7C2115, 0x46463C35,
	0x718D1EC0, 0xB3DF0FB8, 0x8ECB52C3, 0x37A46B88, 0x5CA5E315, 0xD57D5293,
	0x93390C7D, 0x2C950E42, 0x533D7589, 0xE14CD1F5, 0xFF61C2AD, 0xC8419696,
	0x32991AC2, 0x5C0BFEFD, 0x6AFB2C1C, 0xCA3EA69A
};
#else
#define STEPS 3000
static const word want[] = {
	0xF557C4D6, 0xF61A808C, 0xA05FEEE8, 0x5FA7B2AB, 0x39D7168E, 0xC5D06636,
	0x3B781319, 0xE2D93C37, 0xEB717499, 0x498E5A2E, 0x1A27ED86, 0xB2C83685,
	0x5282E823, 0xD65AA323, 0xD7E8070E, 0x59DD6D21, 0x345AC200, 0xFD0C386B,
	0x5064EE6B, 0x01C83A4E, 0xC885B434, 0xB2D609AD
};
#endif

#ifdef SHOW
int printf(const char *, ...);
#endif

int main(void)
{
	union number a, b;
	int test, i, wrong = 0;

	for (test = 0; test < 22; test++) {
		sum = 0;
		for (i = 0; i < STEPS; i++) {
			if (test < 7) {
				a = any(8, 0);
				b = any(8, a.w[1] >> 20 & 2047);
				two8(test, a.d, b.d);
			} else if (test < 14) {
				a = any(4, 0);
				b = any(4, a.w[0] >> 23 & 255);
				two4(test - 7, a.f, b.f);
			} else
				integers(test - 14);
		}
#ifdef SHOW
		printf("0x%08X,%s", sum, test % 6 == 5 ? "\n\t" : " ");
#endif
#ifdef NO_LONG_LONG
		if (test == 16 || test == 17 || test == 20 || test == 21)
			continue;
#endif
		if (sum != want[test] && wrong == 0)
			wrong = test + 1;
	}
	return wrong;
}
