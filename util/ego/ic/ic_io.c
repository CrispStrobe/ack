/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*  I N T E R M E D I A T E   C O D E
 *
 *  I C _ I O . C
 */

#include <stdio.h>
#include <em_pseu.h>
#include <em_spec.h>
#include <arch.h>
#include "ego/share/types.h"
#include "ego/share/debug.h"
#include "ic.h"
#include "ic_lookup.h"
#include "ego/share/alloc.h"
#include "ic_io.h"

static short libstate;
static long bytecnt;

static FILE* infile; /* The current EM input file */

static int readbyte(void)
{
	if (libstate == ARCHIVE)
	{
		/* If we're reading from an archive file, we'll
		 * have to count the number of characters read,
		 * to know where the current module ends.
		 */
		if (bytecnt == 0L)
			return EOF;
		bytecnt--;
	}
	return getc(infile);
}

static int readbyte_checked(void)
{
	int c = readbyte();

	if (c == EOF)
		error("unexpected EOF in EM input");
	return c;
}

short readshort(void)
{
	int l_byte = readbyte_checked();
	int h_byte = readbyte_checked();
	unsigned int u = (unsigned int)l_byte | ((unsigned int)h_byte << 8);

	return (short)(u >= 0x8000U ? (int)u - 0x10000 : (int)u);
}

#ifdef LONGOFF
offset readoffset(void)
{
	int b0 = readbyte_checked();
	int b1 = readbyte_checked();
	int b2 = readbyte_checked();
	int b3 = readbyte_checked();
	uint32_t u = (uint32_t)b0
	           | ((uint32_t)b1 << 8)
	           | ((uint32_t)b2 << 16)
	           | ((uint32_t)b3 << 24);

	if (u >= 0x80000000U)
		return -(offset)(0x7FFFFFFFU - (u - 0x80000000U)) - 1;
	return (offset)u;
}
#endif

short get_int(void)
{

	switch (table2())
	{
		default:
			error("int expected");
		case CSTX1:
			return (tabval);
	}
}

char readchar(void)
{
	int c = readbyte();
	if (c == EOF)
		error("unexpected end of EM string");
	return (char)c;
}

offset get_off(void)
{

	switch (table2())
	{
		default:
			error("offset expected");
		case CSTX1:
			return ((offset)tabval);
#ifdef LONGOFF
		case CSTX2:
			return (tabval2);
#endif
	}
}

/* A missing byte must not turn into label 255 or 65535. */
static unsigned read_label(int token)
{
	int low = readbyte();
	int high = (token == sp_ilb2 || token == sp_dlb2) ? readbyte() : 0;

	if (low == EOF || high == EOF)
		error("unexpected end of EM label");
	return (unsigned)low | ((unsigned)high << 8);
}

static void inident(void)
{
	int n;
	char* p = string;
	int c;

	n = get_int();
	if (n < 0)
		error("negative EM identifier length");
	if (n == 0)
		error("empty EM identifier");
	while (n--)
	{
		c = readbyte();
		if (c == EOF)
			error("unexpected end of EM identifier");
		if (p < &string[IDL])
			*p++ = (char)c;
	}
	*p++ = 0;
}

static int read_doff_symbol(void)
{
	int sym = readbyte();

	switch (sym)
	{
		case sp_dlb1:
		case sp_dlb2:
			sprintf(string, ".%u", read_label(sym));
			return DLBX;
		case sp_dnam:
			inident();
			return DLBX;
		case EOF:
			error("unexpected EOF in sp_doff symbol");
		default:
			error("symbol expected");
	}
}

static int read_doff_offset(void)
{
	int tok = readbyte();

	if (tok == EOF)
		error("unexpected EOF in sp_doff offset");
	if (tok >= sp_fcst0 && tok < sp_fcst0 + sp_ncst0)
	{
		tabval = (short)(tok - sp_zcst0);
		return VALX1;
	}
	switch (tok)
	{
		case sp_cst2:
			tabval = readshort();
			return VALX1;
#ifdef LONGOFF
		case sp_cst4:
			tabval2 = readoffset();
			return VALX2;
#endif
		default:
			error("offset expected");
	}
}

int table3(int n)
{

	switch (n)
	{
		case sp_ilb1:
		case sp_ilb2:
			tabval = (short)read_label(n);
			return (ILBX);
		case sp_dlb1:
		case sp_dlb2:
			sprintf(string, ".%u", read_label(n));
			return (DLBX);
		case sp_dnam:
			inident();
			return (DLBX);
		case sp_pnam:
			inident();
			return (n);
		case sp_cst2:
			tabval = readshort();
			return (CSTX1);
#ifdef LONGOFF
		case sp_cst4:
			tabval2 = readoffset();
			return (CSTX2);
#endif
		case sp_doff:
			(void)read_doff_symbol();
			return read_doff_offset();
		default:
			return (n);
	}
}

int table1(void)
{
	int n;

	n = readbyte();
	if (n == EOF)
		return (ATEOF);
	if ((n <= sp_lmnem) && (n >= sp_fmnem))
	{
		tabval = n;
		return (INST);
	}
	if ((n <= sp_lpseu) && (n >= sp_fpseu))
	{
		tabval = n;
		return (PSEU);
	}
	if ((n < sp_filb0 + sp_nilb0) && (n >= sp_filb0))
	{
		tabval = n - sp_filb0;
		return (ILBX);
	}
	return (table3(n));
}

int table2(void)
{
	int n;

	n = readbyte();
	if ((n < sp_fcst0 + sp_ncst0) && (n >= sp_fcst0))
	{
		tabval = n - sp_zcst0;
		return (CSTX1);
	}
	return (table3(n));
}

static short readmagic(void)
{
	int l_byte = readbyte();
	int h_byte;
	unsigned int u;

	if (l_byte == EOF)
		return -1;
	h_byte = readbyte();
	if (h_byte == EOF)
		return -1;
	u = (unsigned int)l_byte | ((unsigned int)h_byte << 8);
	return (short)(u >= 0x8000U ? (int)u - 0x10000 : (int)u);
}

void file_init(FILE* f, short state, long length)
{
	short n;

	infile = f;
	libstate = state;
	bytecnt = length;
	linecount = 0;
	n = readmagic();
	if (n != (short)sp_magic)
	{
		error("wrong magic number: %d", n);
	}
}

void arch_init(FILE* arch)
{
	short n;

	infile = arch;
	/* An archive's magic is outside any member. In particular, do not
	 * inherit an exhausted member's byte count (or the initial zero). */
	libstate = NO_ARCHIVE;
	bytecnt = 0;
	n = readmagic();
	if (n != (short)ARMAG && n != (short)AALMAG)
	{
		error("wrong archive magic number: %d", n);
	}
}
