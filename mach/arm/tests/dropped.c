/*
 * An argument that is known to be 0 although its operands are not: the peephole
 * optimizer drops their value from the stack in the middle of the arguments,
 * with `asp'. The global optimizer counted two bytes for each short and thought
 * that the next `asp' could do that as well, so all arguments were in the wrong
 * place.
 */
#include <stdio.h>

void show(short a, short b, int c, int d)
{
	printf("%d %d %d %d\n", a, b, c, d);
}

void shorts(int x, int y)
{
	show(x, y, ((y & 1) * (int)((unsigned)0 >> 9)) & 256, 10);
}

void chars(int x, int y)
{
	show((char)x, (short)(y + 1), ((x & 3) * (int)((unsigned)0 >> 9)) & 256, y);
}

int main(void)
{
	shorts(1, 2);
	shorts(-3, 70);
	chars(5, 6);
	return 0;
}
