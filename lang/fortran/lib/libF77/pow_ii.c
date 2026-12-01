#include "f2c.h"

integer pow_ii(ap, bp)
integer *ap, *bp;
{
integer pow, x, n;

pow = 1;
x = *ap;
n = *bp;

if(n < 0)
	{
	if (x == 1) return 1;
	if (x == -1) return (n & 1) ? -1 : 1;
	/* Integer reciprocals truncate to zero. Retain the target arithmetic
	 * trap for zero raised to a negative exponent. */
	return x ? 0 : pow / x;
	}
else if(n > 0)
	for( ; ; )
		{
		if(n & 01)
			pow *= x;
		if(n >>= 1)
			x *= x;
		else
			break;
		}
return(pow);
}
