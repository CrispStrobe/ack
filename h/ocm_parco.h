/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/*	parco.h - Define names for simulation routines
 *
 *      This file is to be included by users of the higher-level routines
 *
 */

#ifndef ACK_OCCAM_PARCO_H
#define ACK_OCCAM_PARCO_H
#include <stddef.h>

void pc_begin(void *s_brk, ptrdiff_t id);
void resumenext(void);
void parend(void);
void resume(ptrdiff_t id);
void coend(void);
int pc_fork(ptrdiff_t id);

#define nullid	((ptrdiff_t) 0)
	/* I.e. a 0 of type "pointer difference" */

#define parbegin(sbrk)		pc_begin(sbrk, nullid)
#define parfork()		pc_fork(nullid)
#define cobegin(sbrk, id)	pc_begin(sbrk, id)
#define cofork(id)		pc_fork(id)

extern int deadlock;
#endif
