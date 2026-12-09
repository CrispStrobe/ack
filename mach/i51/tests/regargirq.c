/* Register arguments (I51-PLAN M3.24) in an interrupt handler: the Timer 0
 * handler calls exported procedures with register arguments -- a leaf, a
 * procedure with a frame or a static variant, and through a pointer --
 * while the main program calls the same ones; both must get their own
 * arguments. (led gives a procedure reached from both the program and the
 * interrupts its frame variant: the register entry then pushes.) */
#include "test.h"
#include "part.h"

#if defined(__stc89) || defined(__mcs51)
#define RELOAD_HI 0xc0
#else
#define RELOAD_HI 0xfe
#endif

volatile unsigned int ticks, bad;

int mix(int a, int b) { return a * 7 - b; }

int both(int a, int b)
{
	int v[3];
	v[0] = a;
	v[1] = b;
	v[2] = mix(a, b);
	return v[0] + v[1] + v[2];
}

int (*volatile pboth)(int, int) = both;

void isr_timer0(void)
{
	unsigned int t = ticks;
	if (mix(t, 3) != (int)(t * 7 - 3) || both(t, 1) != (int)(t + 1 + t * 7 - 1)
	    || pboth(2, t) != (int)(2 + t + 14 - t))
		bad++;
	ticks = t + 1;
	TH0 = RELOAD_HI;
	TL0 = 0x00;
}

int main(void)
{
	unsigned int i, errs = 0;

	TMOD = (TMOD & 0xf0) | 0x01;     /* timer 0, 16-bit */
	TH0 = RELOAD_HI;
	TL0 = 0x00;
	SETB(ET0);
	SETB(EA);
	SETB(TR0);
	for (i = 0; i < 3000; i++)
		if (both(i, 5) != (int)(i + 5 + i * 7 - 5) || mix(5, i) != (int)(35 - i)
		    || pboth(i, 1) != (int)(i + 1 + i * 7 - 1))
			errs++;
	CLRB(EA);
	CLRB(TR0);
	ASSERT(errs == 0);
	ASSERT(bad == 0);
	ASSERT(ticks > 10);
	finished();
	return 0;
}
