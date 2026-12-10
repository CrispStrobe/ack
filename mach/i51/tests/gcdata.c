/* Data gc (I51-PLAN M3.28): led -O also deletes the data items (globals,
 * statics, string literals) nothing kept refers to, and keeps an item
 * that code addresses past its label together with what that address
 * reaches. This file links whole as one object; scripts/test-i51-gc.py
 * checks with anm (and the HEX bytes, for the literals) that the unused
 * ones are gone and the others stay, and this run that the kept ones
 * hold the right values. */
#include "test.h"

/* unused: an initialised global, a bss array, a static */
int gcd_unused_global = 0x1234;
char gcd_unused_bss[16];
static int gcd_unused_static[3] = { 7, 8, 9 };

/* data only an unused procedure refers to, and its string literal */
static int gcd_dead_only[3] = { 4, 5, 6 };
int puts(const char*);
int gcd_dead_proc(int a)
{
	puts("GCD-DEAD-LITERAL");
	return gcd_dead_only[a & 1] + gcd_unused_static[0];
}

/* used: a global, a bss array, a literal */
int gcd_used = 21;
char gcd_buf[4];
static const char* volatile gcd_msg;

/* addressed past its label only: one past the end, then back */
static int gcd_arr[4] = { 10, 20, 30, 40 };
int* gcd_end(void) { return &gcd_arr[4]; }
/* and below it (an array whose first index is not 0) */
static int gcd_base[3] = { 50, 60, 70 };
int gcd_at(int i) { return (gcd_base - 2)[i]; }

int main(void)
{
	volatile int k = 2;
	gcd_msg = "GCD-USED-LITERAL";
	gcd_buf[k] = (char)gcd_used;
	ASSERT(gcd_buf[2] == 21);
	ASSERT(gcd_msg[4] == 'U');
	ASSERT(gcd_end()[-1] == 40);
	ASSERT(gcd_end()[-k - 2] == 10);
	ASSERT(gcd_at(k) == 50);
	ASSERT(gcd_at(k + 2) == 70);
	finished();
	return 0;
}
