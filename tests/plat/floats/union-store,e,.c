#include "test.h"

/* A stored double changes both words of a union. The PowerPC code generator
 * forgot the second word and used the old value from a register. */

union both { int i[2]; double d; };

double zero = 0.0;

int second(double* p)
{
	union both u;

	u.i[1] = 5;
	u.d = *p;
	return u.i[1] == 5;
}

int first(double* p)
{
	union both u;

	u.i[0] = 5;
	u.d = *p;
	return u.i[0] == 5;
}

void _m_a_i_n(void)
{
	ASSERT(second(&zero) == 0);
	ASSERT(first(&zero) == 0);
	finished();
}
