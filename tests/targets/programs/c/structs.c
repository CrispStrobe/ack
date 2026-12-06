/* A struct type, an array of structs and nested field access. */
#include <stdio.h>

struct point {
	int x;
	int y;
};

static struct point path[4];

int main(void)
{
	struct point origin;
	int i, sum;

	origin.x = 1;
	origin.y = 2;
	for (i = 0; i < 4; ++i) {
		path[i].x = i;
		path[i].y = i * i;
	}
	sum = origin.x + origin.y;
	for (i = 0; i < 4; ++i)
		sum += path[i].x + path[i].y;
	printf("%d %d\n", sum, path[3].y);
	return 0;
}
