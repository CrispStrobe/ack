#include <stdio.h>
#include "bc_io.h"
#include "lib.h"

/* OPEN and EOF, apart from file.c: a program that opens no file does not
 * link fopen. */

#if MAXCHAN == 0
/* No user channels (<ack/plat.h>): _setchan has already refused the
 * channel with error 27, so OPEN links no fopen. */
void _opnchn(int reclen, String* fname, String* mode)
{
	error(27);
}
#else
void _opnchn(int reclen, String* fname, String* mode)
{
	/* channel has been set */
	FILE* f;
	int m;

#ifdef DEBUG
	printf("open %d %s %s \n", reclen, mode->strval, fname->strval);
#endif
	/* check for opened/closed file */
	if (_fdtable[_chann].fd)
		error(30);
	switch (*mode->strval)
	{
		case 'O':
		case 'o':
			if ((f = fopen(fname->strval, "wb")) == NULL)
				error(28);
			m = OMODE;
			break;
		case 'I':
		case 'i':
			if ((f = fopen(fname->strval, "rb")) == NULL)
				error(28);
			m = IMODE;
			break;
		case 'r':
		case 'R':
		case 'a':
		case 'A':
			if ((f = fopen(fname->strval, "ab")) == NULL)
				error(28);
			m = RMODE;
			break;
		default:
			/* error 29 (bad file mode); no printf, which would link
			 * the whole formatting runtime into every OPEN */
			error(29);
	}
	_chanwr = _chanrd = _fdtable[_chann].fd = f;
	_fdtable[_chann].fname = fname->strval;
	_fdtable[_chann].reclength = reclen;
	_fdtable[_chann].mode = m;
#ifdef DEBUG
	printf("file descr %d\n", f);
#endif
}
#endif

void _opnchn2(int reclen, int modech, String* fname)
{
	char mbuf[2];
	String mstr;

	mbuf[0] = (char)modech;
	mbuf[1] = 0;
	mstr.strval = mbuf;
	mstr.strcount = 9999;
	mstr.strlength = 1;
	_opnchn(reclen, fname, &mstr);
}

int _ioeof(int channel)
{
#if MAXCHAN == 0
	/* channel 0 (DATA) has no file and there are no user channels */
	error(3);
	return 0;
#else
	FILE* fd;
	char c;
	if (channel < 0 || channel > MAXCHAN)
		error(3);
	fd = _fdtable[channel].fd;
	if (fd == 0)
		error(3);
	c = fgetc(fd);
	if (feof(_fdtable[channel].fd))
		return (-1);
	ungetc(c, fd);
	return (0);
#endif
}
