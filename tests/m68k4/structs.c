#include <stdio.h>

struct point {
	int x, y;
};

struct box {
	struct point lo, hi;
	char tag[8];
	long serial;
};

static struct box make(int a, int b, int c, int d, long s)
{
	struct box r;

	r.lo.x = a;
	r.lo.y = b;
	r.hi.x = c;
	r.hi.y = d;
	r.tag[0] = 'b';
	r.tag[1] = 0;
	r.serial = s;
	return r;
}

int main(void)
{
	struct box p, q;
	struct point *pp;

	p = make(1, 2, 30, 40, 123456789L);
	q = p;
	q.hi.x += 5;
	pp = &q.lo;
	printf("%d %d %d %d %s %ld\n", p.lo.x, p.lo.y, p.hi.x, p.hi.y,
	    p.tag, p.serial);
	printf("%d %d %d %d %ld\n", q.lo.x, q.lo.y, q.hi.x, q.hi.y, q.serial);
	printf("point %d %d size=%d\n", pp->x, pp->y, (int)sizeof(struct box));
	return 0;
}
