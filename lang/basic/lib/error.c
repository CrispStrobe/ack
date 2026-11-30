#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include "lib.h"
#ifdef __ACK
#include <ack/plat.h>
#endif
#ifndef ACKCONF_WANT_RUNTIME_ERROR_TEXT
#define ACKCONF_WANT_RUNTIME_ERROR_TEXT 1 /* 0: report errors by number only */
#endif

int _errsym;
int _erlsym;

/* error takes an error value in the range of 0-255 */
/* and generates a trap */

#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
char* errortable[255] = {
	/* 0  */ "",
	/* 1  */ "RETURN without GOSUB",
	/* 2  */ "Out of data",
	/* 3  */ "Illegal function call",
	/* 4  */ "Overflow",
	/* 5  */ "Out of memory",
	/*  6 */ "Undefined line ",
	/*  7 */ "Subscript out of range",
	/*  8 */ "Redimensioned array",
	/*  9 */ "Division by zero",
	/* 10 */ "Illegal indirect",
	/* 11 */ "Type mismatch",
	/* 12 */ "Out of string space",
	/* 13 */ "String too long",
	/* 14 */ "String formula too complex",
	/* 15 */ "Can't continue",
	/* 16 */ "Undefined user function",
	/* 17 */ "No resume",
	/* 18 */ "Resume without error",
	/* 19 */ "Unprintable error",
	/* 20 */ "Missing operand",
	/* 21 */ "Line buffer overflow",
	/* 22 */ "FOR without NEXT",
	/* 23 */ "WHILE without WEND",
	/* 24 */ "WEND without WHILE",
	/* 25 */ "Field overflow",
	/* 26 */ "Internal error",
	/* 27 */ "Bad file number",
	/* 28 */ "File not found",
	/* 29 */ "Bad file mode",
	/* 30 */ "File already open",
	/* 31 */ "Disk IO error",
	/* 32 */ "File already exists",
	/* 33 */ "Disk full",
	/* 34 */ "Input past end",
	/* 35 */ "Bad record number",
	/* 36 */ "Bad file name",
	/* 37 */ "Direct statement in file",
	/* 38 */ "Too many files",
	/* 39 */ "File not open",
	/* 40 */ "Syntax error in data",
	0
};
#endif

#if !ACKCONF_WANT_RUNTIME_ERROR_TEXT
/* Numeric diagnostics on constrained targets must not pull printf and its
 * entire formatting runtime into even an END-only program. */
static void report_text(const char* text)
{
	const char* end = text;
	while (*end)
		end++;
	write(1, text, (int)(end - text));
}

static void report_number(int number)
{
	char buffer[3 * sizeof(unsigned int) + 1];
	char* p = buffer + sizeof(buffer);
	unsigned int magnitude = number < 0 ? 0U - (unsigned int)number : number;
	do
		*--p = '0' + magnitude % 10;
	while (magnitude /= 10);
	if (number < 0)
		*--p = '-';
	write(1, p, (int)(buffer + sizeof(buffer) - p));
}

void _basic_report(int number, int fatal)
{
	report_text("LINE ");
	report_number(_erlsym);
	report_text(fatal ? ": FATAL ERROR: trap " : ":ERROR ");
	report_number(number);
	report_text("\n");
}
#endif

void error(int index)
{
	_setline();
#if ACKCONF_WANT_RUNTIME_ERROR_TEXT
	if (index < 0 || index > 40)
		printf("LINE %d:ERROR %d: Unprintable error\n", _erlsym, index);
	else
		printf("LINE %d:ERROR %d: %s\n", _erlsym, index, errortable[index]);
#else
	_basic_report(index, 0);
#endif
	_errsym = index;
	_trap();
}
