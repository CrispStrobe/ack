/* A restart with the variables dirty (I51-PLAN M3.23): .start clears
 * only what must start at zero -- the uninitialised idata variables
 * (.ibss), the HIN/HOUT/HIN2 byte and, in xdata, BSS with the trap state
 * -- and copies the initialised ones, so the second pass, entered from
 * code with the variables changed, must find them as the first did. The
 * pass mark lies in free xdata above BSS, which nothing clears. */
#include "test.h"

static unsigned char c;              /* .ibss */
static int i;
static long l;
static unsigned char bytes[3];
static int init = 1234;              /* .idata */
static char cinit = 'x';
static int big[8];                   /* xdata BSS */

#define PASS (*(volatile unsigned char*)((char*)&big[7] + 24))

static void dirty(void)
{
	c = 0xa5;
	i = -1;
	l = -1L;
	bytes[0] = bytes[2] = 0x5a;
	init = 1;
	cinit = 0;
	big[0] = big[7] = 77;
}

int main(void)
{
	ASSERT(c == 0 && i == 0 && l == 0 && bytes[0] == 0 && bytes[2] == 0);
	ASSERT(init == 1234 && cinit == 'x');
	ASSERT(big[0] == 0 && big[7] == 0);
	if (PASS != 0x5a)
	{
		dirty();
		ASSERT(c == 0xa5 && i == -1 && init == 1 && big[7] == 77);
		PASS = 0x5a;
		((void (*)(void))0)(); /* the reset vector */
		ASSERT(0);
	}
	PASS = 0;
	finished();
	return 0;
}
