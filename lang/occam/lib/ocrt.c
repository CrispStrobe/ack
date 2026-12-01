/* $Id$ */
/*	ocrt.c - Occam runtime support */
#include <stdlib.h>
#include <stddef.h>
#include "ocm_chan.h"

typedef char channel_layout_check[
    sizeof(chan) == sizeof(int) + sizeof(long) ? 1 : -1];
typedef char channel_value_offset_check[
    offsetof(chan, c.val) == sizeof(int) ? 1 : -1];

int chandes[]= { 0, 0, sizeof(int)+sizeof(long) };
int worddes[]= { 0, 0, sizeof(long) };
int bytedes[]= { 0, 0, 1 };
long any;

void catch(int sig, char *file, int line)
/* Catches traps in the occam program */
{
	char *mes;

	switch (sig) {
	case 0:
	case 1:
		mes="array bound error";
		break;
	case 6:
		mes="division by zero";
		break;
	case 8:
		mes="undefined variable";
		break;
	default:
		return;
	}
	fprintf(stderr, "%s (%d) F: %s\n", file, line, mes);
	abort();
}

chan file[OCM_FILE_COUNT];
FILE *unix_file[OCM_FILE_COUNT];

void initfile(void)
{
	int i;
	chan *c=file;

	for (i=0; i<OCM_FILE_COUNT; i++) {
		c->type=C_T_FILE;
		c->f.flgs=0;
		(c++)->f.index=i;
	}
	file[0].f.flgs|=C_F_INUSE;
	unix_file[0]=stdin;

	file[1].f.flgs|=C_F_INUSE;
	unix_file[1]=stdout;

	file[2].f.flgs|=C_F_INUSE;
	unix_file[2]=stderr;
}
