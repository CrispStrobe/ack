/*
  (c) copyright 1988 by the Vrije Universiteit, Amsterdam, The Netherlands.
  See the copyright notice in the ACK home directory, in the file "Copyright".
*/

/*
  Module:	program termination routines
  Author:	Ceriel J.H. Jacobs
  Version:	$Id$
*/

#include <unistd.h>
#include "libm2.h"
/* CallAtEnd's archive member owns its table and installs this dispatcher.
 * Programs which never register an epilogue need only one pointer. */
void (*_m2_epilogue)(void) = 0;

void _cleanup(void)
{
	if (_m2_epilogue)
		(*_m2_epilogue)();
}

void halt(void)
{
	_cleanup();
	_exit(0);
}
