/* $Id$ */
/*
 * Predeclared Turbo/FPC stderr text file bound to file descriptor 2.
 * Kept in its own object file so programs that do not reference stderr
 * never link it into small targets.
 */

#include "pc.h"

extern struct file _pstderr;

struct file _pstderr = {
	_pstderr.bufadr,
	MAGIC | TXTBIT | WRBIT | EOFBIT | ELNBIT,
	"STDERR",
	2,
	1,
	1,
	1,
	{ 0 }
};
