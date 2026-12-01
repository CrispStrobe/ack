/* Variables in internal RAM (I51-PLAN M3.12): mach/i51/be keeps file
 * statics whose address is never taken in idata, and IDATA(name)
 * variables everywhere; every kind of access to them, beside variables
 * that must stay in xdata. */
#include "test.h"
#if defined(__SDCC)
#define IDATA(name) name
#else
#include <i51code.h>
#endif

static unsigned char c;              /* .ibss, one byte */
static int i;
static long l;
static int arr[3];                   /* only constant indices */
static unsigned char bytes[4];
static int init = 1234;              /* .idata: copied at reset */
static long linit = 0x12345678L;
static char cinit = 'x';
static int taken;                    /* its address is taken: xdata */
static int* const pt = &taken;
int IDATA(counter);                  /* exported, in idata by name */
int IDATA(started) = 7;

static int count_calls(void)
{
	static int calls;            /* a static local */
	return ++calls;
}

static int depth(int n)
{
	/* recursion: the hardware stack starts above the variables */
	if (n == 0)
		return i;
	return depth(n - 1) + 1;
}

int main(void)
{
	int k;

	ASSERT(c == 0 && i == 0 && l == 0 && arr[0] == 0 && arr[2] == 0);
	ASSERT(bytes[0] == 0 && bytes[3] == 0 && IDATA(counter) == 0);
	ASSERT(init == 1234 && linit == 0x12345678L && cinit == 'x');
	ASSERT(IDATA(started) == 7);

	c = 200;
	c++;
	c += 60;                     /* wraps at 8 bits */
	ASSERT(c == 5);
	i = -3;
	i++;
	i--;
	i--;
	ASSERT(i == -4);
	i = 0;
	ASSERT(i == 0);
	i = 0xff;
	i++;                         /* carry into the high byte */
	ASSERT(i == 0x100);
	i--;
	ASSERT(i == 0xff);
	i = 0;
	i--;                         /* borrow from the high byte */
	ASSERT(i == -1);
	l = 70000L;
	l += 70000L;
	l -= 1;
	ASSERT(l == 139999L);
	l = -l;
	ASSERT(l == -139999L);

	arr[0] = 11;
	arr[1] = 22;
	arr[2] = arr[0] + arr[1];
	ASSERT(arr[2] == 33);
	bytes[0] = 1;
	bytes[3] = bytes[0] + 0xfe;
	ASSERT(bytes[3] == 0xff && bytes[1] == 0);

	init += 1;
	linit ^= 0x0f0f0f0fL;
	cinit -= 'a' - 'A';
	ASSERT(init == 1235 && linit == 0x1d3b5977L && cinit == 'X');

	for (k = 0; k < 300; k++)
		IDATA(counter) += 2;
	ASSERT(IDATA(counter) == 600);
	IDATA(started)--;
	ASSERT(IDATA(started) == 6);

	ASSERT(count_calls() == 1 && count_calls() == 2 && count_calls() == 3);

	*pt = 5;
	ASSERT(taken == 5);

	i = 9;
	ASSERT(depth(20) == 29);
	finished();
	return 0;
}
