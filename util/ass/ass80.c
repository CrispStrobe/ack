/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

#include <stdint.h>
#include <stdbool.h>
#include "ass00.h"
#include "assex.h"
#include "assrl.h"
#include <stddef.h>
#include <stdio.h>
#include <errno.h>
#include <string.h>
#include <stdarg.h>
#include "system.h"

/*
 * this file contains several library routines.
 */

/* VARARGS1 */
static void pr_error(const char* string1, va_list ap)
{
	/*
	 * diagnostic output
	 */
	fprintf(stderr, "%s: ", progname);
	if (curfile)
	{
		fprintf(stderr, "file %s", curfile);
		if (archmode)
			fprintf(stderr, " (%.14s)", archhdr.ar_name);
		fprintf(stderr, ": ");
	}
	if (pstate.s_curpro)
	{
		fprintf(stderr, "proc %s, ", pstate.s_curpro->p_name);
	}
	fprintf(stderr, "line %d: ", line_num);
	vfprintf(stderr, string1, ap);
	fprintf(stderr, "\n");
}

/* VARARGS1 */
void error(const char* string1, ...)
{
	va_list ap;
	va_start(ap, string1);
	pr_error(string1, ap);
	va_end(ap);
	nerrors++;
}

/* VARARGS1 */
void werror(const char* string1, ...)
{
	va_list ap;
	if (wflag)
		return;

	va_start(ap, string1);
	pr_error(string1, ap);
	va_end(ap);
}

void fatal(char* s)
{
	/*
	 * handle fatal errors
	 */
	error("Fatal error: %s", s);
	dump(0);
	exit(EXIT_FAILURE);
}

int xgetc(FILE* af)
{
	int nextc;
	nextc = fgetc(af);
	if (nextc == EOF)
		fatal("unexpected end of file");
	return nextc;
}

void xputc(int c, FILE* af)
{
	fputc(c, af);
	if (ferror(af))
		fatal("write error");
}

void putblk(FILE* stream, char* from, int amount)
{
	for (; amount > 0; amount--, from++)
	{
		fputc((unsigned char)*from, stream);
		if (ferror(stream))
			fatal("write error");
	}
}

int getblk(FILE* stream, char* from, int amount)
{
	for (; amount > 0; amount--, from++)
	{
		int ch = fgetc(stream);
		if (ch == EOF)
			return 1;
		*from = (char)ch;
	}
	return 0;
}

void xput16(int w, FILE* f)
{
	unsigned int u = (unsigned int)w;
	/*
	 * two times xputc
	 */
	xputc((int)(u & 0xffU), f);
	xputc((int)((u >> 8) & 0xffU), f);
}

void xputarb(int l, cons_t w, FILE* f)
{
	uint64_t u = (uint64_t)(int64_t)w;
	while (l-- > 0)
	{
		xputc((int)(u & 0xffU), f);
		u >>= 8;
	}
}

void put8(int n)
{
	xputc(n, tfile);
	textoff++;
}

void put16(int n)
{
	unsigned int u = (unsigned int)n;
	/*
	 * note reversed order of bytes.
	 * this is done for faster interpretation.
	 */
	xputc((int)((u >> 8) & 0xffU), tfile);
	xputc((int)(u & 0xffU), tfile);
	textoff += 2;
}

void put32(cons_t n)
{
	uint32_t u = (uint32_t)n;
	put16((int)(u >> 16));
	put16((int)(u & 0xffffU));
}

void put64(cons_t n)
{
	fatal("put64 called");
}

int xget8(void)
{
	/*
	 * Read one byte from ifile.
	 */
	if (libeof && inpoff >= libeof)
		return EOF;
	inpoff++;
	return fgetc(ifile);
}

unsigned int get8(void)
{
	int nextc;
	/*
	 * Read one byte from ifile.
	 */
	nextc = xget8();
	if (nextc == EOF)
	{
		if (libeof)
			fatal("Tried to read past end of arentry\n");
		else
			fatal("end of file on input");
	}
	return nextc;
}

cons_t xgetarb(int l, FILE* f)
{
	uint64_t val = 0;
	int shift = 0;
	int c = 0;

	while (l--)
	{
		/* val += ((cons_t)(c = ctrunc(xgetc(f))))<<shift ;
		   Bug here: shifts with too large shift counts
		  get unspecified results. --Ceriel */
		c = ctrunc(xgetc(f));
		if (shift < (int)(8 * sizeof(cons_t)))
		{
			val += ((uint64_t)(unsigned char)c) << shift;
		}
		shift += 8;
	}
	/* Wide text relocations carry signed compact addends in a placeholder
	 * the size of the whole instruction (at most six bytes, not four). */
	if (wide_mode && c >= 128 && shift > 0 && shift < (int)(8 * sizeof(cons_t)))
		val -= UINT64_C(1) << shift;
	else if (c == 0377 && shift > 8 && ((shift >> 3) & 1))
	{
		while (shift < (int)(8 * sizeof(cons_t)))
		{
			val += ((uint64_t)(unsigned char)c) << shift;
			shift += 8;
		}
	}
	return (cons_t)val;
}

void ext8(int b)
{
	/*
	 * Handle one byte of data.
	 */
	if (wide_mode && (uint64_t)dataoff >= UINT32_MAX)
		fatal("EM44W serialized loadfile exceeds 32-bit size limit");
	++dataoff;
	xputc(b, dfile);
}

void extword(cons_t w)
{
	/* Assemble the word constant w.
	 * NOTE: The bytes are written low to high.
	 */
	uint64_t u = (uint64_t)(int64_t)w;
	int i;
	for (i = wordsize; i > 0; i--)
	{
		ext8((int)(u & 0xffU));
		u >>= 8;
	}
}

void extarb(int size, long value)
{
	/* Assemble the 'size' constant value.
	 * The bytes are again written low to high.
	 */
	uint64_t u = (uint64_t)(int64_t)value;
	int i;
	for (i = size; i > 0; i--)
	{
		ext8((int)(u & 0xffU));
		u >>= 8;
	}
}

void extadr(uint64_t a)
{
	/* Assemble the pointer constant a.
	 * NOTE: The bytes are written low to high.
	 */
	int i;
	for (i = ptrsize; i > 0; i--)
	{
		ext8(a & 0xff);
		a >>= 8;
	}
}

void xputa(uint64_t a, FILE* f)
{

	int i;
	for (i = ptrsize; i > 0; i--)
	{
		xputc(a & 0xff, f);
		a >>= 8;
	}
}

uint64_t xgeta(FILE* f)
{

	int i, shift;
	uint64_t val;
	val = 0;
	shift = 0;
	for (i = ptrsize; i > 0; i--)
	{
		val |= (uint64_t)xgetc(f) << shift;
		shift += 8;
	}
	return val;
}

int icount(int size)
{
	int amount;
	if (size <= 0)
		fatal("illegal descriptor size");
	amount = (dataoff - lastoff) / size;
	if (amount > MAXBYTE)
		fatal("Descriptor overflow");
	return amount;
}

void set_mode(int mode)
{

	if (datamode == mode)
	{ /* in right mode already */
		switch (datamode)
		{
			case DATA_CONST:
				if ((dataoff - lastoff) / wordsize < MAXBYTE)
					return;
				break;
			case DATA_BYTES:
				if (dataoff - lastoff < MAXBYTE)
					return;
				break;
			case DATA_IPTR:
			case DATA_DPTR:
				if ((dataoff - lastoff) / ptrsize < MAXBYTE)
					return;
				break;
			case DATA_ICON:
			case DATA_FCON:
			case DATA_UCON:
			case DATA_BSS:
				break;
			default:
				return;
		}
		set_mode(DATA_NUL); /* flush current descriptor */
		set_mode(mode);
		return;
	}
	switch (datamode)
	{ /* terminate current mode */
		case DATA_NUL:
			break; /* nothing to terminate */
		case DATA_CONST:
			lastheader->r_val.rel_i = icount(wordsize);
			lastheader->r_typ = RELHEAD;
			datablocks++;
			break;
		case DATA_BYTES:
			lastheader->r_val.rel_i = icount(1);
			lastheader->r_typ = RELHEAD;
			datablocks++;
			break;
		case DATA_DPTR:
		case DATA_IPTR:
			lastheader->r_val.rel_i = icount(ptrsize);
			lastheader->r_typ = RELHEAD;
			datablocks++;
			break;
		default:
			datablocks++;
			break;
	}
	datamode = mode;
	switch (datamode)
	{
		case DATA_NUL:
			break;
		case DATA_CONST:
			ext8(HEADCONST);
			lastheader = data_reloc(chp_cast 0, dataoff, RELNULL);
			ext8(0);
			lastoff = dataoff;
			break;
		case DATA_BYTES:
			ext8(HEADBYTE);
			lastheader = data_reloc(chp_cast 0, dataoff, RELNULL);
			ext8(0);
			lastoff = dataoff;
			break;
		case DATA_IPTR:
			ext8(HEADIPTR);
			lastheader = data_reloc(chp_cast 0, dataoff, RELNULL);
			ext8(0);
			lastoff = dataoff;
			break;
		case DATA_DPTR:
			ext8(HEADDPTR);
			lastheader = data_reloc(chp_cast 0, dataoff, RELNULL);
			ext8(0);
			lastoff = dataoff;
			break;
		case DATA_ICON:
			ext8(HEADICON);
			ext8(int_cast consiz);
			break;
		case DATA_FCON:
			ext8(HEADFCON);
			ext8(int_cast consiz);
			break;
		case DATA_UCON:
			ext8(HEADUCON);
			ext8(int_cast consiz);
			break;
		case DATA_REP:
			ext8(HEADREP);
			break;
		case DATA_BSS:
			ext8(HEADBSS);
			break;
		default:
			fatal("Unknown mode in set_mode");
	}
}

FILE* tmpfil(void)
{
	FILE* stream = sys_tmpfile();
	if (!stream)
	{
		error("cannot create temporary file in %s: %s",
			sys_gettmpdir(), strerror(errno));
		dump(0);
		exit(EXIT_FAILURE);
	}
	return stream;
}

void rewind_tmpfil(FILE* stream)
{
	if (sys_rewind(stream) != 0)
	{
		error("cannot rewind temporary file in %s: %s",
			sys_gettmpdir(), strerror(errno));
		exit(EXIT_FAILURE);
	}
}
