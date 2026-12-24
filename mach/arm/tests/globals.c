/* Values of globals and of pointers that are still in a register, and stores
 * that change the memory in between. */
#include <stdio.h>

typedef unsigned long long U;

struct item { int a, b; U c; short d; char e; } one, two;
unsigned seed = 1;
U wide = 0x9E3779B97F4A7C15ULL;
int table[6] = { 1, 2, 3, 4, 5, 6 };
int *link = &table[1];
volatile int stop, count;
union { int i; unsigned char b[4]; short h[2]; } both;

unsigned next(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
U next64(void) { wide ^= wide << 13; wide ^= wide >> 7; wide ^= wide << 17; return wide; }

/* p and q can be the same */
int alias(struct item *p, struct item *q)
{
	int before = p->a, r;

	q->a = before + 5;
	r = p->a;
	q->b = r * 2;
	p->b++;
	q->c += p->b;
	p->c ^= q->c << 33;
	return r + p->a + q->b + (int)p->c + (int)(p->c >> 32);
}

/* a pointer to a global, and one that is changed itself */
int names(int *p)
{
	int x = table[1], y;

	*p = x + 10;
	y = table[1];
	table[2] = y + table[1];
	*link = 7;
	link++;
	*link += table[1];
	link--;
	return table[1] * 100 + table[2] + y + x;
}

/* the pointer comes from the memory it points to */
struct node { struct node *next; int n; } n3 = { 0, 3 }, n2 = { &n3, 2 }, n1 = { &n2, 1 };

int walk(struct node *p)
{
	int s = p->n;

	p = p->next; s = s * 10 + p->n;
	p = p->next; s = s * 10 + p->n;
	return s;
}

/* a part of a word */
int parts(int v)
{
	int r;

	both.i = v;
	both.b[1] = 0x55;
	r = both.i;
	both.h[1] = -2;
	r ^= both.i;
	one.d = v; one.e = v;
	return r + one.d + one.e;
}

/* a local that is changed by a pointer to it */
int local(int v)
{
	int a[3], *p = a, x;

	a[0] = v; a[1] = v + 1; a[2] = v + 2;
	x = a[1];
	p[x - v] = 50;
	return x + a[1] + a[0] * a[2];
}

/* the register of a value is used for something else */
int again(int k)
{
	int r = seed * 3;

	r = (r << 3) + seed;
	r ^= seed >> k;
	if (r & 1)
		r += seed;
	seed += r;
	return r * seed + (seed ^ r);
}

int waiting(int n)
{
	int before;

	stop = n;
	before = stop + stop;
	count += 2;
	return before + stop - stop + count;
}

int main(void)
{
	int i;

	for (i = 0; i < 5; i++) {
		U w;

		printf("%x ", next());
		w = next64();
		printf("%x:%x ", (unsigned)(w >> 32), (unsigned)w);
		printf("%d %d ", alias(&one, &two), alias(&one, &one));
		printf("%d %d ", names(&table[1]), names(&table[4]));
		printf("%d %d %d %d %d\n", walk(&n1), parts(i * 70000 + 3), local(i),
		    again(i + 1), waiting(i));
	}
	printf("%x:%x %d %d %d\n", (unsigned)(one.c >> 32), (unsigned)two.c, one.b, two.a, table[3]);
	return 0;
}
