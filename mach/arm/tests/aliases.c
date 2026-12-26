/* A write through the second pointer must invalidate a cached load through
 * the first. Keep both values live alongside widened and repeated arguments. */
extern int printf(const char *, ...);

static void show(int old, unsigned a, int current, int repeated, unsigned b)
{
	printf("%d %u %d %d %u\n", old, a, current, repeated, b);
}

void change(int *first, int *second, unsigned short value)
{
	int old = *first;
	*second = (int)value;
	show(old, value, *first, old, (unsigned short)old);
}

int main(void)
{
	int a = -1, b = 0;
	change(&a, &a, 65535);
	change(&a, &b, 32768);
	change(&b, &b, 1);
	return 0;
}
