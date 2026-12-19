/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.

 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#include <stdlib.h>
#include <stdio.h>
#include "out.h"
#include "arch.h"
#include "object.h"
#include "obj.h"

extern void rd_fatal(void);


int rd_arhdr(FILE* fd, struct ar_hdr *arhdr)
{
    char buf[AR_TOTAL];
    char *c = buf;
    char *p = arhdr->ar_name;
    size_t i;

    i = fread(c, 1, AR_TOTAL, fd);
    if (i == 0) return 0;
    if (i != AR_TOTAL) {
        rd_fatal();
        return 0; /* A returning callback cannot supply the missing header bytes. */
    }
    i = AR_NAME_MAX;
    while (i--) {
        *p++ = *c++;
    }
    /* Archive longs have a signed high word first; the date is an unsigned
     * 32-bit seconds value and dates beyond 2038 map to 2106. */
    arhdr->ar_date = (uint32_t)uget2(c) << 16 | uget2(c + 2); c += 4;
    arhdr->ar_uid = *c++;
    arhdr->ar_gid = *c++;
    arhdr->ar_mode = get2(c); c += 2;
    arhdr->ar_size = get2(c) * 65536L + (long)uget2(c + 2);
    return 1;
}
