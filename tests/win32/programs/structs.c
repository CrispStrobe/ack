#include <stdio.h>
#include <string.h>

/* Structures, including a pointer to one, an array of them, and one with a
 * nested structure. */

struct point
{
	int x;
	int y;
};

struct rect
{
	struct point ul;
	struct point lr;
	char name[8];
};

static int area(struct rect *r)
{
	return (r->lr.x - r->ul.x) * (r->lr.y - r->ul.y);
}

int main(void)
{
	struct point p;
	struct rect r;
	struct rect rs[2];
	int i;

	p.x = 3;
	p.y = 4;
	printf("p=(%d,%d)\n", p.x, p.y);

	r.ul.x = 0;
	r.ul.y = 0;
	r.lr.x = 10;
	r.lr.y = 5;
	strcpy(r.name, "box");
	printf("rect %s area=%d\n", r.name, area(&r));

	for (i = 0; i < 2; i++)
	{
		rs[i].ul = p;
		rs[i].lr.x = p.x + i + 1;
		rs[i].lr.y = p.y + i + 2;
	}
	printf("rs[0] area=%d rs[1] area=%d\n", area(&rs[0]), area(&rs[1]));
	return 0;
}
