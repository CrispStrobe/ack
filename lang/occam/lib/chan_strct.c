/* $Id$ */
/*	chan_struct.c - channel routines for more structured objects */
#include "ocm_chan.h"

void cbyte_in(char *b, chan *c)
{
	long v;
	chan_in(&v, c);
	*b= (char) v;
}

void c_wa_in(long *a, unsigned z, chan *c)
{
	while (z--)
		chan_in(a++, c);
}

void c_ba_in(char *a, unsigned z, chan *c)
{
	while (z--) {
		long v;
		chan_in(&v, c);
		*a++ = (char) v;
	}
}

void c_wa_out(long *a, unsigned z, chan *c)
{
	while (z--)
		chan_out(*a++, c);
}

void c_ba_out(char *a, unsigned z, chan *c)
{
	while (z--)
		chan_out((long) (*a++ &0377), c);
}
