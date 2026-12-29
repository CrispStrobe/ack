/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 * Author: Hans van Staveren
 */
#include <string.h>
#include "assert.h"
#include "param.h"
#include "tables.h"
#include "types.h"
#include <cg_pattern.h>
#include "data.h"
#include "result.h"
#include "state.h"
#include "extern.h"
#include "subr.h"
#include "salloc.h"



extern int nstab;	/* salloc.c */

#ifndef STONSTACK
extern string myalloc();

state_p stlist=0;
#endif


static void bmove(const void *from, void *to, size_t nbytes)
{
	if (nbytes > 0)
		memcpy(to, from, nbytes);
}

#ifdef STONSTACK
void savestatus(state_p sp)
{
#else
void savestatus(void)
{
	state_p sp;

	if ((sp=stlist)==0)
		sp = (state_p) myalloc( sizeof( *sp ) );
	else
		stlist=sp->st_next;
#endif
	sp->st_sh = stackheight;
	bmove(fakestack, sp->st_fs, (size_t)stackheight * sizeof(token_t));
	sp->st_na = nallreg;
	bmove(allreg, sp->st_ar, (size_t)nallreg * sizeof(int));
	sp->st_ct = curtoken;
	bmove(dollar, sp->st_do, LONGESTPATTERN * sizeof(result_t));
	bmove(machregs, sp->st_mr, NREGS * sizeof(struct reginfo));
	sp->st_ne = nemlines;
	bmove(emlines, sp->st_el, (size_t)nemlines * sizeof(struct emline));
	sp->st_em = emp;
	sp->st_se = saveemp;
	sp->st_tl = tokpatlen;
	sp->st_ns = nstab;
}

void restorestatus(state_p sp)
{
	stackheight = sp->st_sh;
	bmove(sp->st_fs, fakestack, (size_t)stackheight * sizeof(token_t));
	nallreg = sp->st_na;
	bmove(sp->st_ar, allreg, (size_t)nallreg * sizeof(int));
	curtoken = sp->st_ct;
	bmove(sp->st_do, dollar, LONGESTPATTERN * sizeof(result_t));
	bmove(sp->st_mr, machregs, NREGS * sizeof(struct reginfo));
	nemlines = sp->st_ne;
	bmove(sp->st_el, emlines, (size_t)nemlines * sizeof(struct emline));
	emp = sp->st_em;
	saveemp = sp->st_se;
	tokpatlen = sp->st_tl;
	popstr(sp->st_ns);
}

#ifndef STONSTACK
void freestatus(state_p sp)
{
	sp->st_next = stlist;
	stlist = sp;
}
#endif


