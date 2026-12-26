/* A C function in a Pascal program, which traps integer overflow: the
 * difference of two pointers must not. */
struct three { char c[3]; };
struct twenty { char c[20]; };
static struct three threes[10];
static struct twenty twenties[10];

int distance3(int i, int j)
{
	struct three *p = threes + i, *q = threes + j;
	return p - q;
}

int distance20(int i, int j)
{
	struct twenty *p = twenties + i, *q = twenties + j;
	return p - q;
}
