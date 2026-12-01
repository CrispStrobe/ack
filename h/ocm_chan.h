/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*	ocm_chan.h - channel definitions */
#ifndef ACK_OCCAM_CHAN_H
#define ACK_OCCAM_CHAN_H
#include <stdio.h>
#include "ocm_parco.h"

typedef union channel {
	struct {		/* Interprocess channel */
		char _type;	/* Channel type, see note */
		char synch;	/* State in channel synchronization */
#if EM_WSIZE > 2
		/* The Occam frontend reserves one word before the value.  Some
		 * word-4 C targets (DOS386) align longs to only two bytes. */
		char _pad[EM_WSIZE - 2];
#endif
		long val;	/* Transmitted value */
	} c;
	struct {		/* File channel */
		char _type;	/* Dummy field, see note */
		char index;	/* Index in the file array */
		char flgs;	/* Status flags: in use & readahead */
		char preread;	/* Possible preread character */
	} f;
} chan;
#define type		c._type	/* Channel type */
/* Note: The channel type should not be part of each structure in chan. But
 * the C alignment rules would make chan about 50% bigger if we had done it
 * the right way. Note that the order of fields in a struct cannot be a problem
 * as long as struct c is the largest within the union.
 */

#define C_T_CHAN	0	/* Type of a interprocess channel */
#define C_T_FILE	1	/* Type of a file channel */

#define C_S_FREE	0	/* IP channel is free */
#define C_S_ANY		1	/* IP channel contains data */
#define C_S_ACK		2	/* IP channel data is removed */

#define C_F_EOF		(-1L)	/* File channel returns EOF */
#define C_F_TEXT	(-2L)	/* File channel becomes line oriented */
#define C_F_RAW		(-3L)	/* File channel becomes character oriented */

#define C_F_INUSE	0x01	/* File channel is connected to a UNIX file */
#define C_F_READAHEAD	0x02	/* File channel has a preread character */

/* Bare-metal i51 has three UART console channels and no filesystem. */
#ifdef __i51
#define OCM_FILE_COUNT 3
#else
#define OCM_FILE_COUNT 20
#endif
extern chan file[OCM_FILE_COUNT];	/* Array of file channels */
extern FILE *unix_file[OCM_FILE_COUNT];	/* Buffered UNIX files, where available */

void c_init(chan *c, unsigned z);
void chan_in(long *v, chan *c);
void cbyte_in(char *b, chan *c);
void c_wa_in(long *a, unsigned z, chan *c);
void c_ba_in(char *a, unsigned z, chan *c);
void chan_out(long v, chan *c);
void c_wa_out(long *a, unsigned z, chan *c);
void c_ba_out(char *a, unsigned z, chan *c);
int chan_any(chan *c);
#endif
