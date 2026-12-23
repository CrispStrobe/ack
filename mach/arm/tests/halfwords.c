/* Bytes and halfwords in locals, globals and behind pointers, with offsets
 * that fit in LDRH, LDRSB, LDRSH and STRH and with larger ones. */
#include <stdio.h>

struct h { char c; signed char s; short a, b[200]; unsigned short u; };
struct h global = { 1, -2, -300, { 5, -6, 7 }, 65000 };

int load(struct h *p, int i)
{
	return p->s + p->a * 2 + p->b[i] * 3 + p->b[190] + p->u;
}

void store(struct h *p, int i, int v)
{
	p->a = v; p->b[i] = v + 1; p->u = v - 1; p->b[199] = v * 3; p->s = v;
}

int locals(int v)
{
	short x = v; unsigned short y = v; signed char z = v; unsigned char w = v;
	short *q = &x; unsigned short *r = &y; signed char *t = &z;

	(*q)++; --*r; *t += 3;
	return x * 3 + y + z * 7 + w;
}

int externals(void)
{
	return global.a + global.b[1] + global.u + global.s + 0x12345 + 1000;
}

int five(int a, int b, int c, int d, int e)
{
	return a + b * 2 + c * 3 + d * 4 + e * 5;
}

int main(void)
{
	struct h h; short big[300]; int i;

	h = global;
	for (i = 0; i < 300; i++)
		big[i] = -i * 100;
	printf("%d %d %d\n", load(&h, 1), externals(), locals(-70000));
	store(&h, 3, -1234);
	store(&global, 2, 40000);
	h.b[190] = big[299] + big[3];
	printf("%d %d %d %d\n", load(&h, 3), load(&global, 2), externals(), locals(33333));
	printf("%d %d\n", five(1, 2, 3, 4, 5), five(i, load(&h, 1), externals(), locals(4), 0x7654321));
	return 0;
}
