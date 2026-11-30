/* SFR and bit access through the generated part header (I51-PLAN M3.4). */
#include "test.h"
#include "part.h"

int main(void)
{
	unsigned char v;

	TL0 = 0x5a;
	TH0 = 0xa5;
	ASSERT(TL0 == 0x5a);
	ASSERT(TH0 == 0xa5);
	v = TL0;
	TL0 = v + 1;
	ASSERT(TL0 == 0x5b);
	TL0 |= 0x80;
	ASSERT(TL0 == 0xdb);
	TL0 &= 0x0f;
	ASSERT(TL0 == 0x0b);

	CLRB(EX0);
	ASSERT(!GETB(EX0));
	SETB(EX0);
	ASSERT(GETB(EX0));
	ASSERT((IE & 0x01) == 0x01);
	CLRB(EX0);
	ASSERT(!GETB(EX0));
	SETB(ET1);
	ASSERT(IE == 0x08);
	CLRB(ET1);
	ASSERT(IE == 0x00);

	finished();
	return 0;
}
