#ifndef OCCAM_UNIXIO_H
#define OCCAM_UNIXIO_H

#include <stdio.h>

#define OCM_NOT_READY (-2)
int ocm_getc_nowait(FILE *fp);
void ocm_file_mode(FILE *fp, long mode);

#endif
