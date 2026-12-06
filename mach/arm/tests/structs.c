/* T-S1 structs: passed by value, returned by value, nested calls.
 *
 * struct point is 8 bytes, struct rect 16 (two points), struct tagged 12
 * (two ints and a char) and struct big 24 (six ints), so the copy sizes 8,
 * 12, 16 and 24 are all exercised: eight bytes goes through the register
 * pair patterns, the larger ones through the block copy loops.
 */
#include <stdio.h>

struct point { int x, y; };
struct rect { struct point lo, hi; };
struct tagged { int x, y; char tag; };
struct big { int v[6]; };

static struct point make(int x, int y)
{
	struct point p;

	p.x = x;
	p.y = y;
	return p;
}

static struct point add(struct point a, struct point b)
{
	return make(a.x + b.x, a.y + b.y);
}

static int sum(struct point p)
{
	return p.x + p.y;
}

static struct rect mkrect(int w, int h)
{
	struct rect r;

	r.lo.x = 0;
	r.lo.y = 0;
	r.hi.x = w;
	r.hi.y = h;
	return r;
}

static int area(struct rect *r)
{
	return (r->hi.x - r->lo.x) * (r->hi.y - r->lo.y);
}

static int barea(struct rect r)
{
	return (r.hi.x - r.lo.x) * (r.hi.y - r.lo.y);
}

static struct tagged mktagged(int x, int y, char c)
{
	struct tagged t;

	t.x = x;
	t.y = y;
	t.tag = c;
	return t;
}

static int taggedsum(struct tagged t)
{
	return t.x + t.y + t.tag;
}

static struct big mkbig(int base)
{
	struct big b;
	int i;

	for (i = 0; i < 6; i++)
		b.v[i] = base + i;
	return b;
}

static int bigsum(struct big b)
{
	int i, s;

	s = 0;
	for (i = 0; i < 6; i++)
		s += b.v[i];
	return s;
}

int main(void)
{
	struct point p;
	struct rect rect;
	struct rect rs[2];
	struct tagged t;
	struct big big;

	p = make(3, 4);
	printf("p=(%d,%d)\n", p.x, p.y);

	rect = mkrect(5, 10);
	printf("rect area %d\n", area(&rect));

	rs[0] = mkrect(1, 2);
	rs[1] = mkrect(2, 3);
	printf("rs areas %d and %d\n", barea(rs[0]), barea(rs[1]));

	t = mktagged(3, 4, 'A');
	printf("tagged %c: %d\n", t.tag, taggedsum(t));

	big = mkbig(1);
	printf("big sum %d, v[5] %d\n", bigsum(big), big.v[5]);

	/* A struct returned from one call and passed straight into another,
	   with the by-value call nested inside an argument list. */
	printf("nested %d\n", sum(add(make(1, 2), make(3, 4))));

	return 0;
}
