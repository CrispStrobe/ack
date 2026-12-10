/* $Source$
 * $State$
 * $Revision$
 */

#include <unistd.h>

/*
 * The Pascal runtime links against unlink() (rewrite of a named file and its
 * dynamic-array temporaries).  This port does not import DeleteFileA yet, so
 * removing a file returns -1 instead of leaving the link unresolved.
 */

int unlink(const char* path)
{
	(void)path;
	return -1;
}
