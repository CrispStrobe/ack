/* Section gc (I51-PLAN M3.26): led -O deletes the procedures nothing
 * reaches from .start, main, the interrupt vectors or -u, and keeps every
 * one whose address is taken -- in code (a pointer called later) or in
 * initialised data (a table of handlers). This file links whole as one
 * object; scripts/test-i51-gc.py checks with anm that the unused ones
 * are gone and the others stay, and this run that the kept ones work. */
#include "test.h"

/* unused: a global, a static, and a chain only an unused one calls */
int gc_unused_global(int a) { return a * 7 + 3; }
static int gc_unused_leaf(int a) { return a ^ 0x55; }
int gc_unused_caller(int a) { return gc_unused_leaf(a) + gc_unused_global(a); }

/* called directly */
int gc_direct(int a) { return a * 2 + 1; }

/* address taken in code, called through a pointer */
static int gc_taken(int a) { return a + 100; }
int (*volatile gc_fp)(int);

/* address taken only in initialised data */
static int gc_tab0(int a) { return a - 1; }
static int gc_tab1(int a) { return a << 1; }
int (*const gc_table[2])(int) = { gc_tab0, gc_tab1 };

/* data only the unused code names would be dead too; data stays */
int gc_data[4] = { 1, 2, 3, 4 };

int main(void)
{
	volatile int k = 5;
	ASSERT(gc_direct(k) == 11);
	gc_fp = gc_taken;
	ASSERT(gc_fp(k) == 105);
	ASSERT(gc_table[0](k) == 4);
	ASSERT(gc_table[1](k) == 10);
	ASSERT(gc_data[k & 3] == 2);
	finished();
	return 0;
}
