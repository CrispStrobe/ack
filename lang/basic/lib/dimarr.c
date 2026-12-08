#include <stdlib.h>
#include "lib.h"

#define MAXDIMS 10

static int _dimbuf[MAXDIMS];

void _dimset(int idx, int upper)
{
	if (idx >= 0 && idx < MAXDIMS)
		_dimbuf[idx] = upper;
}

void _dimarr(void **basep, int *descs, int ndims, int elemsz, int base)
{
	int i;
	long size = 1;

	if (ndims < 1 || ndims > MAXDIMS)
		error(3);

	for (i = ndims - 1; i >= 0; i--)
	{
		int hi = _dimbuf[i];
		if (hi < base)
			hi = base;
		descs[i * 3 + 0] = base;
		descs[i * 3 + 1] = hi - base;
		descs[i * 3 + 2] = (int)(size * elemsz);
		size = size * (long)(hi + 1 - base);
	}

	if (*basep)
		free(*basep);
	*basep = calloc((size_t)size, (size_t)elemsz);
	if (!*basep)
		error(5);
}
