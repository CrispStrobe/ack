/* Structs: squared length of (3,4) is 25. */
#include <stdio.h>

struct point {
	int x;
	int y;
};

struct point p;

int main(void)
{
	p.x = 3;
	p.y = 4;
	printf("%d\n", p.x * p.x + p.y * p.y);
	return 0;
}
