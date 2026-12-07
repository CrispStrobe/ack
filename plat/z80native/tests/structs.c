#include <stdio.h>

struct point {
	int x;
	int y;
};

static struct point mid(struct point a, struct point b)
{
	struct point r;

	r.x = (a.x + b.x) / 2;
	r.y = (a.y + b.y) / 2;
	return r;
}

int main(void)
{
	struct point p, q, m;

	p.x = 10; p.y = 20;
	q.x = 30; q.y = 50;
	m = mid(p, q);
	printf("%d %d\n", m.x, m.y);
	return 0;
}
