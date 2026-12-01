/* A C interrupt handler (Timer 0) preempts the runtime at arbitrary
 * points; the main computation must come out the same as with interrupts
 * off (I51-PLAN M3.4). */
#include "test.h"
#include "part.h"

/* Timer 0 reload: on the 1T parts the timer counts at a twelfth of the
 * instruction rate; on the 12T STC89 at the same rate, so its handler
 * (32-bit multiply and divide, thousands of cycles) needs a longer period
 * or interrupts would arrive faster than it returns. */
#if defined(__stc89) || defined(__mcs51)
#define RELOAD_HI 0xc0
#else
#define RELOAD_HI 0xfe
#endif

volatile unsigned int ticks;
/* A file static: mach/i51/be keeps it in idata, shared with the handler. */
static volatile unsigned int iticks;

void isr_timer0(void)
{
	unsigned long t = ticks;

	t = t * 3 + 1;           /* use the EM stack and 32-bit helpers */
	ticks = (unsigned int)((t - 1) / 3) + 1;
	TH0 = RELOAD_HI;
	TL0 = 0x00;
	iticks++;
}

static unsigned long work(unsigned int n)
{
	unsigned long sum = 0;
	unsigned int i;

	for (i = 1; i <= n; i++)
		sum = sum * 31 + (unsigned long)i * i % 977;
	return sum;
}

int main(void)
{
	unsigned long with, without;

	TMOD = (TMOD & 0xf0) | 0x01;     /* timer 0, 16-bit */
	TH0 = RELOAD_HI;
	TL0 = 0x00;
	SETB(ET0);
	SETB(EA);
	SETB(TR0);
	with = work(2000);
	CLRB(EA);
	CLRB(TR0);

	ASSERT(ticks > 10);              /* the handler ran, many times */
	ASSERT(iticks == ticks);
	without = work(2000);
	ASSERT(with == without);
	finished();
	return 0;
}
