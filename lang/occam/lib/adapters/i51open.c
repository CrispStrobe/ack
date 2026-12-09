/* Occam open: no filesystem exists on the bare part. */
#include <errno.h>

void b_open(char *mode, char *name, long *index)
{
    (void)mode;
    (void)name;
    *index = -ENODEV;
}
