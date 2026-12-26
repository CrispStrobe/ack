/* Words of eight bytes that got lost on the way to a function */
extern int printf(const char *, ...);

void show(long long x)
{
	printf("%d %u\n", (int)(x >> 32), (unsigned)x);
}

int small(int a, unsigned char b)
{
	return a * 1000 + b;
}

/* The sign of the first argument was put where the second one was. */
void sign(int x)
{
	volatile unsigned long long v = x;
	unsigned char c = v;

	printf("%d\n", small(65536 ? c : v, (unsigned)v));
}

/* One push for several words needs its registers in order. */
static long long words(unsigned short a, int b, unsigned char c, long long d,
    unsigned long long e)
{
	show(d);
	show(e);
	return a + b + c;
}

int main(void)
{
	sign(5);
	sign(200);
	show(words(-8, 0, 1, 1, 2));
	show(words(3, 1, 0, -1, 1LL << 32));
	/* a constant is as long as its type */
	show(-(-2147483647 - 1));
	show(~2147483647);
	return 0;
}
