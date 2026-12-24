#include "test.h"

/* The C compiler copied a struct smaller than a word with an instruction
 * that copies whole words only: nothing was copied, or the program crashed. */

struct one { unsigned char a; };
struct two { unsigned char a, b; };
struct three { unsigned char a, b, c; };

struct one gone = { 9 };
struct two gtwo = { 7, 8 };
struct three gthree = { 4, 5, 6 };

int one(struct one* q)
{
	struct { struct one s; unsigned char after; } t;

	t.s.a = 1;
	t.after = 3;
	t.s = *q;
	return t.s.a * 10 + t.after;
}

int two(struct two* q)
{
	struct { struct two s; unsigned char after; } t;

	t.s.b = 1;
	t.after = 3;
	t.s = *q;
	return t.s.a * 100 + t.s.b * 10 + t.after;
}

int three(struct three* q)
{
	struct { struct three s; unsigned char after; } t;

	t.s.c = 1;
	t.after = 3;
	t.s = *q;
	return t.s.a * 1000 + t.s.b * 100 + t.s.c * 10 + t.after;
}

int main(void)
{
	ASSERT(one(&gone) == 93);
	ASSERT(two(&gtwo) == 783);
	ASSERT(three(&gthree) == 4563);
	finished();
}
