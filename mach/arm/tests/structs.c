/* T-S1 structs: nested struct passed by pointer and by value. */
#include <stdio.h>

struct point { int x, y; };
struct rect { struct point lo, hi; char tag; };

static int area(struct rect *r)
{
	return (r->hi.x - r->lo.x) * (r->hi.y - r->lo.y);
}

static struct point centre(struct rect r)
{
	struct point p;

	p.x = (r.lo.x + r.hi.x) / 2;
	p.y = (r.lo.y + r.hi.y) / 2;
	return p;
}

int main(void)
{
	struct rect r;
	struct point c;

	r.lo.x = 1; r.lo.y = 2;
	r.hi.x = 11; r.hi.y = 22;
	r.tag = 'r';
	c = centre(r);
	printf("rect %c: area=%d centre=(%d,%d)\n", r.tag, area(&r), c.x, c.y);
	return 0;
}
