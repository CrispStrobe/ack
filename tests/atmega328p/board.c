/* Self-test for a real Uno R3 or classic Nano: see plat/atmega328p/README.md.
 *
 * It prints a line for each check at 9600 baud. The LED on D13 stays on if all
 * passed and blinks if one failed. In a simulator the exit status is 42. */

#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DDRB  (*(volatile unsigned char *)0x24)
#define PORTB (*(volatile unsigned char *)0x25)
#define LED   0x20

struct point { char tag; int x; long y; };

static int passed, failed;
static int initialized = 0x1234;
static int zero[20];
static jmp_buf env;

/* The compiler must not know these values. */
static volatile int seven = 7, minus = -1000;
static volatile long million = 1000000L;
static volatile unsigned char byte = 200;

static void check(const char *name, int ok)
{
	printf("%s: %s\n", name, ok ? "ok" : "FAILED");
	if (ok)
		passed++;
	else
		failed++;
}

static int fib(int n)
{
	return n < 2 ? n : fib(n - 1) + fib(n - 2);
}

static void jump(int n)
{
	char buffer[10];

	memset(buffer, n, sizeof buffer);
	if (n == 0)
		longjmp(env, 5);
	jump(n - 1);
	if (buffer[3] != n)
		failed++;
}

static int compare(const void *a, const void *b)
{
	return *(const int *)a - *(const int *)b;
}

static int memory(void)
{
	int i, sum = 0;

	for (i = 0; i < 20; i++)
		sum |= zero[i];
	return sum == 0 && initialized == 0x1234;
}

static int structs(void)
{
	struct point a, b;

	a.tag = 'a';
	a.x = minus;
	a.y = million;
	b = a;
	a.x = 0;
	return b.tag == 'a' && b.x == -1000 && b.y == 1000000L;
}

static int sorted(void)
{
	static int v[8] = { 5, -3, 900, 0, 12, -700, 8, 1 };
	int i;

	qsort(v, 8, sizeof v[0], compare);
	for (i = 1; i < 8; i++)
		if (v[i - 1] > v[i])
			return 0;
	return v[0] == -700 && v[7] == 900;
}

int main(void)
{
	volatile long wait;
	int r;

	DDRB |= LED;
	printf("ACK self-test\n");
	check("memory", memory());
	check("int", minus / seven == -142 && minus % seven == -6
		&& seven * 300 == 2100 && (unsigned char)(byte + 100) == 44);
	check("long", million / seven == 142857L && million % seven == 1L
		&& million * -3L == -3000000L && (million >> 4) == 62500L);
	check("struct", structs());
	check("calls", fib(12) == 144);
	check("qsort", sorted());
	r = setjmp(env);
	if (r == 0)
		jump(6);
	check("longjmp", r == 5);
	printf("%d passed, %d failed\n", passed, failed);

	PORTB |= LED;
	while (failed) {
		for (wait = 0; wait < 60000L; wait++)
			;
		PORTB ^= LED;
	}
	return 42;
}
