#include <stdlib.h>
#include <string.h>
#include "f2c.h"
#include "fio.h"

/* Preserve all MXUNIT unit numbers without reserving every record at startup.
 * Pages keep record addresses stable and put the standard units 0, 5 and 6
 * together. Looking up an unopened unit must not allocate a page. */
#define UNIT_PAGE 8
static unit *unit_pages[(MXUNIT + UNIT_PAGE - 1) / UNIT_PAGE];

unit *f77_find_unit(int n)
{
	unit *p;
	if (n < 0 || n >= MXUNIT) return NULL;
	p = unit_pages[n / UNIT_PAGE];
	return p ? &p[n % UNIT_PAGE] : NULL;
}

unit *f77_get_unit(int n)
{
	int page;
	unit *p;
	if (n < 0 || n >= MXUNIT) return NULL;
	page = n / UNIT_PAGE;
	p = unit_pages[page];
	if (!p)
	{
		int count = MXUNIT - page * UNIT_PAGE;
		if (count > UNIT_PAGE) count = UNIT_PAGE;
		p = (unit *)malloc(count * sizeof(*p));
		if (!p) return NULL;
		memset(p, 0, count * sizeof(*p));
		unit_pages[page] = p;
	}
	return &p[n % UNIT_PAGE];
}

int f77_unit_number(unit *p)
{
	int n;
	if (!p) return -1;
	for (n = 0; n < MXUNIT; ++n)
		if (f77_find_unit(n) == p) return n;
	return -1;
}
