/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include "ocm_chan.h"

static char *cstring(const char *s)
{
    unsigned int len = (unsigned char)*s++;
    char *result = malloc(len + 1);
    if (result != NULL) {
        memcpy(result, s, len);
        result[len] = 0;
    }
    return result;
}

void b_open(char *mode, char *name, long *index)
{
    FILE *fp;
    char *cmode, *cname;
    int i, saved_errno;

    for (i = 0; i < OCM_FILE_COUNT && (file[i].f.flgs & C_F_INUSE); i++) {}
    if (i == OCM_FILE_COUNT) {
        *index = -EMFILE;
        return;
    }
    cmode = cstring(mode);
    cname = cstring(name);
    if (cmode == NULL || cname == NULL) {
        free(cmode);
        free(cname);
        *index = -ENOMEM;
        return;
    }
    fp = fopen(cname, cmode);
    saved_errno = errno;
    free(cmode);
    free(cname);
    if (fp == NULL) {
        *index = -saved_errno;
    } else {
        file[i].f.flgs = C_F_INUSE;
        unix_file[i] = fp;
        *index = i;
    }
}

void b_close(long index)
{
    if (index < 0 || index >= OCM_FILE_COUNT || !(file[index].f.flgs & C_F_INUSE)) {
        fputs("Occam close: invalid file channel\n", stderr);
        abort();
    }
    fclose(unix_file[index]);
    file[index].f.flgs = 0;
}

void b_exit(long code)
{
    exit((int)code);
}
