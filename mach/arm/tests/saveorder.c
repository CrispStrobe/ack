/* The first value that a function pushes comes directly after the registers
 * that it saves. Their list is not in order. The functions have a local array,
 * so that the stack pointer moves before the registers are saved. */
#include <stdio.h>

volatile unsigned char small = 7;
volatile int word = 11;
int plain = 11;
int out;

int f0(int a, int b) { out += a * b; return out; }
void clear(int *p) { p[0] = p[1] = p[2] = p[3] = 1; }

int three(void)
{
	int room[4];
	register int i, k, v = 3;

	v = small * -80 + v;
	clear(room);
	for (i = 0; i < 4; i++)
		for (k = i; k > 0; k--)
			v += f0(v & 15, i + k);
	return v + room[i & 3];
}

int passed(void)
{
	int room[4];
	register int i, k, v = f0(small, 5);

	clear(room);
	for (i = 0; i < 3; i++)
		for (k = 3; k > i; k--)
			v ^= f0(v & 7, i * k);
	return v + room[k & 3];
}

int also(void)
{
	int room[4];
	register int i, k, v;

	v = f0(3, plain);
	clear(room);
	for (i = 0; i < 3; i++)
		for (k = 3; k > i; k--)
			v ^= f0(v & 7, i * k);
	return v + room[k & 3];
}

int four(int n)
{
	int room[4];
	register int i, k, v, w;

	v = f0(word, small);
	clear(room);
	w = n;
	for (i = 0; i < 3; i++)
		for (k = 3; k > i; k--) {
			v ^= f0(v & 7, i * k + w);
			w += v & 3;
		}
	return v + w + room[k & 3];
}

int main(void)
{
	register int a = 1, b = 20, c = 300, d = 4000, e = 50000, f = 600000;
	int i;

	for (i = 0; i < 3; i++) {
		a += three();
		b += a & 7;
		b += also();
		c += passed();
		d += c & 15;
		e += four(i);
		f += e & 31;
		printf("%d %d %d %d %d %d %d\n", i, a, b, c, d, e, f);
	}
	return 0;
}
