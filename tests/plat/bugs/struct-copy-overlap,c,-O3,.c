#include "test.h"

/* A copy of a whole struct changes its members. The global optimizer missed
 * that for a struct of two words at the top of the frame: it ends at offset
 * 0, which meant "no variable seen yet". The PowerPC code generator missed
 * it for a struct that it copies with a loop. Both used the old member. */

struct two { int a, b; };
struct six { int a, b, c, d, e, f; };

struct two gtwo = { 1, 77 };
struct six gsix = { 1, 2, 44, 4, 5, 6 };

int small(int x, struct two *q)
{
	struct two t;

	t.b = x;
	t = *q;
	return t.b;
}

int large(int x, struct six *q)
{
	struct six t;

	t.c = x;
	t = *q;
	return t.c;
}

int through(int x, struct six *p, struct six *q)
{
	p->c = x;
	*p = *q;
	return p->c;
}

int main(void)
{
	struct six s;

	ASSERT(small(3, &gtwo) == 77);
	ASSERT(large(3, &gsix) == 44);
	ASSERT(through(3, &s, &gsix) == 44);
	finished();
}
