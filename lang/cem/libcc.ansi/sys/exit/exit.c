/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include "atexits.h"

void (*__exit_atexit)(void);
void (*__exit_stdio)(void);

void exit(int status)
{
	/* First the atexit functions, then flush the streams (C11 7.22.4.4),
	 * so that output from an atexit function is not lost. */
	if (__exit_atexit)
		(*__exit_atexit)();
	if (__exit_stdio)
		(*__exit_stdio)();

	_exit(status);
}
