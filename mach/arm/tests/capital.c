/* A static function with a long name has no '_' in front. With a capital it
 * looked like a label inside the function before it, and got lost. */
#include <stdio.h>

int next(int x) { return x + 1; }
static int Increment(int x) { return x + next(x); }
static int Interrupt(int x) { return Increment(x) * next(x); }
static int Counters1(int x) { return Interrupt(x) - next(x); }

int main(void)
{
	printf("%d %d %d\n", Increment(4), Interrupt(2), Counters1(1));
	return 0;
}
