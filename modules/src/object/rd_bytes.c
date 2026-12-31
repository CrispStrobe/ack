/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include <limits.h>
#include <stdlib.h>
#include <stdio.h>
#include "obj.h"

static const int maxchunk = INT_MAX;

extern void rd_fatal(void);

/*
 * We don't have to worry about byte order here.
 * Just read "cnt" bytes from file-descriptor "fd".
 */
void
rd_bytes(FILE* fd, char *string, long cnt)
{
    size_t read_bytes;

    if (cnt < 0) {
        rd_fatal();
        return;
    }
    while (cnt > 0) {
        size_t n = cnt >= maxchunk ? (size_t)maxchunk : (size_t)cnt;

        read_bytes = fread(string, 1, n, fd);
        if (read_bytes != n) {
            rd_fatal();
            return;
        }
        string += n;
        cnt -= (long)n;
    }
}
