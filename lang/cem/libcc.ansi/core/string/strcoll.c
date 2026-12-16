/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include <string.h>
#include <locale.h>

int strcoll(const char* s1, const char* s2)
{
	/* ACK supports only the C locale. */
	return strcmp(s1, s2);
}
