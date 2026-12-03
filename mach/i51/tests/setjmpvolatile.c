/* A volatile automatic modified after setjmp keeps its changed value
 * after longjmp. In particular, a word argument must not be inferred
 * as a variable-pool candidate and restored from the saved pool.
 *
 * Keep three accesses in each target (store, check, resumed read):
 * fewer accesses miss the pool allocator's argument-use threshold.
 */
#include <setjmp.h>
#include "test.h"

static jmp_buf env;
static int before_value = 7, after_value = 19;

int volatile_integer(volatile int value)
{
	if (setjmp(env) == 0)
	{
		value = 9;
		if (value != 9)
			return -1;
		longjmp(env, 1);
	}
	return value;
}

unsigned int volatile_unsigned(volatile unsigned int value)
{
	if (setjmp(env) == 0)
	{
		value = 0xff81u;
		if (value != 0xff81u)
			return 0;
		longjmp(env, 1);
	}
	return value;
}

int volatile_pointer(int* volatile value)
{
	if (setjmp(env) == 0)
	{
		value = &after_value;
		if (value != &after_value)
			return -1;
		longjmp(env, 1);
	}
	return *value;
}

int main(void)
{
	ASSERT(volatile_integer(5) == 9);
	ASSERT(volatile_unsigned(0xff00u) == 0xff81u);
	ASSERT(volatile_pointer(&before_value) == 19);
	finished();
	return 0;
}
