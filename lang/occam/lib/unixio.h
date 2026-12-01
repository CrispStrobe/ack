#ifndef OCCAM_UNIXIO_H
#define OCCAM_UNIXIO_H

#include <stdio.h>

#define OCM_NOT_READY (-2)
#ifdef __i51
/* UART channels carry a descriptor, without allocating emulated FILE objects. */
typedef unsigned int ocm_file;
#define ocm_eof(fp) 0
#else
typedef FILE *ocm_file;
#define ocm_eof(fp) feof(fp)
#endif
int ocm_getc_nowait(ocm_file fp);
void ocm_file_mode(ocm_file fp, long mode);
#if defined(__cpm) || defined(__pc86) || defined(__i51)
void ocm_putc(ocm_file fp, int ch);
#else
#define ocm_putc(fp, ch) putc((ch), (fp))
#endif

#endif
