/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include "atexits.h"

/* The callback table lives with atexit(), so exit-only programs do not reserve
 * NEXITS pointers. Registration installs the dispatcher on the first call. */
void (*__exit_callbacks)(void) = 0;

void exit(int status)
{
	if (__exit_callbacks)
		(*__exit_callbacks)();

	_exit(status);
}
