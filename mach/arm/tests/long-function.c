/* One long function: many constants, some in the middle of code without a
 * jump, and jumps that are too far for the short instructions. */
#include <stdio.h>

typedef unsigned int u;

static u global[4];
static unsigned char bytes[8];

static u twice(u x) { return x + x; }

#define STEP(n) \
	x = x * (n * 0x01234567u + 0x89abcu) + (n ^ 0x55aa1234u); \
	y ^= (n * 0x00fedcb9u) - x; \
	bytes[n & 7] = x; \
	global[n & 3] += bytes[(n + 3) & 7] & 255;
#define STEPS(n) STEP(n) STEP(n + 1) STEP(n + 2) STEP(n + 3) STEP(n + 4)
#define MANY(n) STEPS(n) STEPS(n + 5) STEPS(n + 10) STEPS(n + 15)

static u mix(u a, u b, int times)
{
	u x = a, y = b;
	int i;

	for (i = 0; i < times; i++) {
		if ((x & 0x10001) == 1) {
			MANY(1)
			y += twice(x);
		} else if ((int)x < -70000) {
			MANY(100)
			if (y > 0x80000000u)
				continue;
			MANY(300)
		} else {
			MANY(500)
			MANY(600)
		}
		y += 0x7fff1234u;
	}
	return x + y;
}

int main(void)
{
	int i;

	for (i = 0; i < 6; i++)
		printf("%x ", mix(i * 77777u + 1, i - 3, i + 1));
	printf("%x %x\n", global[0], global[3]);
	return 0;
}
