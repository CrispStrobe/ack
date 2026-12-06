/*
 * Max-stack-depth probe.  Recurses to a fixed depth and records the address
 * of a local in every frame.  The span between the outermost and the
 * innermost frame is the stack this program actually touched; the stride is
 * the frame size the platform's calling convention produced.
 */
#include <stdio.h>

#define DEPTH 16

static unsigned char *low_water;
static unsigned char *high_water;
static int frames;

static void note(unsigned char *local)
{
	if (low_water == 0 || local < low_water)
		low_water = local;
	if (high_water == 0 || local > high_water)
		high_water = local;
}

static int descend(int level)
{
	unsigned char local;

	note(&local);
	++frames;
	if (level < DEPTH)
		return descend(level + 1) + 1;
	return 1;
}

int main(void)
{
	unsigned char local;
	int reached;

	note(&local);
	reached = descend(1);
	printf("stack ok\n");
	/* The measurement goes to stderr so stdout stays identical on every
	 * platform; the kit runner records it in the receipt. */
	fprintf(stderr, "depth %d span %ld stride %ld\n", reached,
	        (long)(high_water - low_water),
	        (long)((high_water - low_water) / (reached - 1)));
	return 0;
}
