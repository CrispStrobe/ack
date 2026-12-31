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

extern void wr_fatal(void);


/*
 * Just write "cnt" bytes to file-descriptor "fd".
 */
void wr_bytes(FILE* fd, const char *buf, long cnt)
{
    size_t written_bytes;

    if (cnt < 0) {
        wr_fatal();
        return;
    }
    while (cnt > 0)
    {
        size_t n = cnt >= maxchunk ? (size_t)maxchunk : (size_t)cnt;

        written_bytes = fwrite(buf, n, 1, fd);
        if (written_bytes != 1)
        {
            wr_fatal();
            return;
        }
        buf += n;
        cnt -= (long)n;
    }
}
