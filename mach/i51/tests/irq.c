/* A C interrupt handler (Timer 0) preempts the runtime at arbitrary
 * points; the main computation must come out the same as with interrupts
 * off (I51-PLAN M3.4). Both copy blocks: on the STC12 and STC15 the
 * runtime's copies keep one pointer in each data pointer (I51-PLAN
 * M3.22), and the handler must leave the one it does not see alone. */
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

/* (int arrays: cem copies them with blm; each destination lies below
 * its source -- the later definition is the lower address -- so that
 * .blm copies forwards, by .xcopy) */
struct blk { int w[8]; };   /* four of them: the STC89 has 256 bytes of xdata */
struct blk hsrc, hdst, msrc, mdst;
struct blk* volatile hp = &hdst;


void isr_timer0(void)
{
	unsigned long t = ticks;

	t = t * 3 + 1;           /* use the EM stack and 32-bit helpers */
	ticks = (unsigned int)((t - 1) / 3) + 1;
	TH0 = RELOAD_HI;
	TL0 = 0x00;
	iticks++;
	hdst = hsrc;             /* a copy from a label (.bcopy) */
	*hp = hsrc;              /* and through a pointer (.xcopy) */
}

/* Copies in the main program while the handler copies too: each
 * destination must get its source, byte for byte. */
static int copies(unsigned int n)
{
	struct blk* volatile p = &mdst;
	unsigned int i, k;

	for (i = 0; i < n; i++)
	{
		for (k = 0; k < 8; k++)
			msrc.w[k] = i + k;
		if (i & 1)
			*p = msrc;
		else
			mdst = msrc;
		for (k = 0; k < 8; k++)
			if (mdst.w[k] != i + k)
				return 0;
	}
	return 1;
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
	ASSERT(copies(400));
	CLRB(EA);
	CLRB(TR0);

	ASSERT(ticks > 10);              /* the handler ran, many times */
	ASSERT(iticks == ticks);
	without = work(2000);
	ASSERT(with == without);
	finished();
	return 0;
}
