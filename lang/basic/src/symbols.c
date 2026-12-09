/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include "symbols.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "bem.h"
#include "eval.h"
#include "gencode.h"
#include "util.h"


/* Symboltable management module */

int	deftype[128];		/* default type declarer */
				/* which may be set by OPTION BASE */


/* Local declarations */
static void get_space(int type,int size);
static int fcnsize(Symbol *f);


void initdeftype(void)
{
	int i;

	for(i=0;i<128;i++) deftype[i]= DOUBLETYPE;
}


int indexbase=0;		/* start of array subscripting */

Symbol	*firstsym = NIL;
Symbol *alternate = NIL;
Symbol *fcn;
static Symbol *fcnretvar = NIL;



Symbol *findglobal(char* str)
{
	Symbol *s;

	for (s = alternate ? alternate : firstsym; s; s = s->nextsym)
		if (strcmp(s->symname, str) == 0)
			return(s);
	return(NIL);
}



Symbol *srchsymbol(char* str)
{
	Symbol *s;

	/* search symbol table entry or create it */
	if (debug) printf("srchsymbol %s\n",str);
	s=firstsym;

	while (s)
	{
		if ( strcmp(s->symname,str)==0) return(s);
		s= s->nextsym;
	}

	/* search alternate list */
	s=alternate;

	while (s)
	{
		if ( strcmp(s->symname,str)==0) return(s);
		s= s->nextsym;
	}

	/* not found, create an empty slot */
	s = (Symbol *) salloc(sizeof(Symbol));
	s->symtype= DEFAULTTYPE;
	s->symname= (char *) salloc((unsigned) strlen(str)+1);
	strcpy(s->symname,str);
	/* Keep forward-referenced FN* names in global scope when inside a function */
	if (fcn && alternate &&
	    (str[0] == 'f' || str[0] == 'F') && (str[1] == 'n' || str[1] == 'N'))
	{
		s->nextsym = alternate;
		alternate = s;
	}
	else
	{
		s->nextsym = firstsym;
		firstsym = s;
	}
	if (debug) printf("%s allocated\n",str);
	return(s);
}



void dcltype(Symbol *s)
{
	/* type declarer */
	int type;

	if ( s->isparam) return;
	type=s->symtype;
	if (type==DEFAULTTYPE)
		/* use the default rule */
		type= deftype[((unsigned char)(*s->symname)) & 0x7f];
	/* generate the emlabel too */
	if ( s->symalias==0)
		s->symalias= dclspace(type);
	s->symtype= type;
	if (debug) printf("symbol set to %d\n",type);
}



void dclarray(Symbol *s)
{
	int i; int size;

	if ( s->symtype==DEFAULTTYPE)
		s->symtype= deftype[((unsigned char)(*s->symname)) & 0x7f];
	if (debug) printf("generate space and descriptors for %d\n",s->symtype);
	if (debug) printf("dim %d\n",s->dimensions);
	s->symalias= genlabel();
	/* generate descriptors */
	size=1;

	for(i=0;i<s->dimensions;i++) {
		s->dimalias[i]= genlabel();
	}

	for(i=s->dimensions-1;i>=0;i--)
	{
		C_df_dlb((label)(s->dimalias[i]));
		C_rom_cst((arith)indexbase);
		C_rom_cst((arith)(s->dimlimit[i]-indexbase));
		C_rom_cst((arith)(size*typesize(s->symtype)));
		size = size* (s->dimlimit[i]+1-indexbase);
	}

	if (debug) printf("size=%d\n",size);
	/* size of stuff */
	C_df_dlb((label)s->symalias);
	get_space(s->symtype,size); /* Van ons. */
}



void dcldynarray(Symbol *s)
{
	if ( s->symtype==DEFAULTTYPE)
		s->symtype= deftype[((unsigned char)(*s->symname)) & 0x7f];
	if (s->symalias == 0)
	{
		s->symalias = genlabel();
		s->dimalias[0] = genlabel();
		s->isdynamic = 1;
		C_df_dlb((label)s->symalias);
		C_bss_cst((arith)BEMPTRSIZE, (arith)0, 1);
		C_df_dlb((label)s->dimalias[0]);
		C_bss_cst((arith)(3 * s->dimensions * BEMINTSIZE), (arith)0, 1);
	}
	if (s->isdynamic)
	{
		C_loc((arith)indexbase);
		C_loc((arith)typesize(s->symtype));
		C_loc((arith)s->dimensions);
		C_lae_dlb((label)s->dimalias[0], (arith)0);
		C_lae_dlb((label)s->symalias, (arith)0);
		C_cal("_dimarr");
		C_asp((arith)(2 * BEMPTRSIZE + 3 * BEMINTSIZE));
	}
}



static void get_space(int type,int size)
{

	switch ( type ) {
		case INTTYPE:
			C_bss_cst((arith)BEMINTSIZE*size,
			   	(arith)0,
			   	1);
			break;
		case FLOATTYPE:
		case DOUBLETYPE:
			C_bss_cst((arith)BEMFLTSIZE*size,
			   	(arith)0,
			   	1);
			break;
		case STRINGTYPE:
			C_bss_cst((arith)BEMPTRSIZE*size,
			   	(arith)0,
			   	1);
			break;
		default:
			error("Space allocated for unknown type");
			break;
		}
}



void defarray(Symbol *s)
{
	/* array is used without dim statement, set default limits */
	int i;
	for(i=0;i<s->dimensions;i++) s->dimlimit[i]=10;
	dclarray(s);
}



int dclspace(int type)
{
	int nr;

	nr= genemlabel();

	switch( type)
	{
		case STRINGTYPE:
			C_bss_cst((arith)BEMPTRSIZE,(arith)0,1);
			break;
		case INTTYPE:
			C_bss_cst((arith)BEMINTSIZE,(arith)0,1);
			break;
		case FLOATTYPE:
		case DOUBLETYPE:
			C_bss_cst((arith)BEMFLTSIZE,(arith)0,1);
			break;
	}
	return(nr);
}



/* SOME COMPILE TIME OPTIONS */
void optionbase(int ival)
{
	if ( ival<0 || ival>1)
		error("illegal option base value");
	else indexbase=ival;
}



void setdefaulttype(int type)
{
	extern char *cptr;
	int	first,last,i;

	/* handcrafted parser for letter ranges */
	if (debug) printf("deftype:%s\n",cptr);
	while ( isspace((unsigned char)*cptr)) cptr++;
	if ( !isalpha((unsigned char)*cptr))
		error("letter expected");
	first= tolower((unsigned char)*cptr++);
	if (*cptr=='-')
	{
		/* letter range */
		cptr++;
		last= tolower((unsigned char)*cptr);
		if ( !isalpha((unsigned char)*cptr))
			error("letter expected");
		else for(i=first;i<=last;i++) {
			deftype[i]= type;
			deftype[toupper(i)]= type;
		}
		cptr++;
	} else {
		deftype[first]=type;
		deftype[toupper(first)]=type;
	}
	if ( *cptr== ',') 
	{
		cptr++;
		setdefaulttype(type);	/* try again */
	}
}


void newscope(Symbol *s)
{
	if (!s) {
		fcn = NIL;
		return;
	}
	if (debug) printf("new scope for %s\n",s->symname);
	alternate= firstsym;
	firstsym = NIL;
	fcn=s;
	if (s->isfunction == 2 || s->isfunction == 4)
		s->dimensions = 0;
	else if ( fcn->dimensions)
		error("Array redeclared");
	s->isfunction=1;
	if ( fcn->symtype== DEFAULTTYPE)
		fcn->symtype=DOUBLETYPE;
}



void dclforwardfunc(Symbol *s, int is_sub)
{
	if (!s)
		return;
	if (!s->isfunction)
	{
		s->isfunction = is_sub ? 4 : 2;
		s->dimensions = 0;
		if (s->symtype == DEFAULTTYPE)
			s->symtype = DOUBLETYPE;
	}
}



void startfunc(Symbol *s)
{
	Symbol *rv;

	if (!s)
		return;
	newscope(s);
	/* Local return variable with same name as the function (ANSI/True BASIC) */
	rv = (Symbol *)salloc(sizeof(Symbol));
	rv->symname = (char *)salloc((unsigned)strlen(s->symname) + 1);
	strcpy(rv->symname, s->symname);
	rv->symtype = s->symtype;
	rv->nextsym = firstsym;
	firstsym = rv;
	dcltype(rv);
	fcnretvar = rv;
}



void exitfunc(void)
{
	if (!fcn || !fcnretvar)
		return;
	C_lae_dlb((label)fcnretvar->symalias, (arith)0);
	C_loi((arith)typestring(fcnretvar->symtype));
	conversion(fcnretvar->symtype, fcn->symtype);
	C_ret((arith)typestring(fcn->symtype));
}



void endfunc(void)
{
	if (!fcn)
	{
		error("END FUNCTION without FUNCTION");
		return;
	}
	if (fcnretvar)
	{
		C_lae_dlb((label)fcnretvar->symalias, (arith)0);
		C_loi((arith)typestring(fcnretvar->symtype));
		endscope(fcnretvar->symtype);
		fcnretvar = NIL;
	}
	else
	{
		C_loc((arith)0);
		endscope(INTTYPE);
	}
}



void startsub(Symbol *s)
{
	if (!s)
		return;
	newscope(s);
	s->isfunction = 3;
	fcnretvar = NIL;
}



void exitsub(void)
{
	if (!fcn)
		return;
	C_ret((arith)0);
}



void endsub(void)
{
	Symbol *s;

	if (!fcn)
	{
		error("END SUB without SUB");
		return;
	}
	C_ret((arith)0);
	C_end((arith)fcnsize(fcn));
	s = firstsym;
	while (s)
	{
		firstsym = s->nextsym;
		(void)free((char *)s);
		s = firstsym;
	}
	firstsym = alternate;
	alternate = NIL;
	fcn = NIL;
	fcnretvar = NIL;
}



/* User defined functions */



void heading(void)
{
	char procname[50];

	if (!fcn)
		return;
	(void) snprintf(procname, sizeof(procname), "_%s", fcn->symname);
        C_pro_narg(procname);
	if ( fcn->symtype== DEFAULTTYPE)
		fcn->symtype= DOUBLETYPE;
}



static int fcnsize(Symbol *f)
{
	/* generate portable function size */
	int	i,sum;  /* sum is NEW */

	if (!f)
		return(0);
	sum = 0;
	for(i=0;i<f->dimensions;i++)
		sum += typesize(f->dimlimit[i]);
	return(sum);
}



void endscope(int type)
{
	Symbol *s;

	if ( debug) printf("endscope");
	if (fcn) {
		conversion(type,fcn->symtype);
		C_ret((arith) typestring(fcn->symtype));
		/* generate portable EM code */
		C_end( (arith)fcnsize(fcn) );
	}
	s= firstsym;

	while (s)
	{
		firstsym = s->nextsym;
		(void) free((char *)s);
		s= firstsym;
	}

	firstsym= alternate;
	alternate = NIL;
	fcn=NIL;
}



void dclparm(Symbol *s)
{
	int size=0;

	if (!s || !fcn)
		return;
	if ( s->symtype== DEFAULTTYPE)
		s->symtype= DOUBLETYPE;
	s->isparam=1;
	if (fcn->dimensions >= MAXDIMENSIONS) {
		error("too many parameters");
		return;
	}
	fcn->dimlimit[fcn->dimensions]= s->symtype;
	fcn->dimensions++;
	s->symalias= -fcn->dimensions;
	if ( debug) printf("parameter %d offset %d\n",fcn->dimensions-1,-size);
}



/* unfortunately function calls have to be stacked as  well */
#define MAXNESTING	50
Symbol	*fcntable[MAXNESTING];
int	fcnindex= -1;



int fcncall(Symbol *s)
{
	if (!s) {
		error("Function not declared");
		if (fcnindex < MAXNESTING - 1) {
			fcnindex++;
			fcntable[fcnindex] = 0;
		}
		return DOUBLETYPE;
	}
	if (!s->isfunction) {
		/* Allow forward / mutually-recursive DEF FN calls; validated at EOF */
		s->isfunction = 2;
		s->dimensions = 0;
		if (s->symtype == DEFAULTTYPE)
			s->symtype = DOUBLETYPE;
	}
	if (fcnindex >= MAXNESTING - 1) {
		error("too many nested function calls");
		return s->symtype;
	}
	fcnindex++;
	fcntable[fcnindex] = s;
	return(s->symtype);
}



int subcall(Symbol *s)
{
	if (!s)
		return 0;
	if (!s->isfunction)
		dclforwardfunc(s, 1);
	if (fcnindex >= MAXNESTING - 1) {
		error("too many nested function calls");
		return 0;
	}
	fcnindex++;
	fcntable[fcnindex] = s;
	return 0;
}



void subend(int parmcount)
{
	Symbol *cf;
	static char concatbuf[50];

	if (fcnindex < 0)
		return;
	cf = fcntable[fcnindex];
	if (!cf) {
		fcnindex--;
		return;
	}
	if (cf->isfunction == 3) {
		if (parmcount < cf->dimensions)
			error("not enough parameters");
		if (parmcount > cf->dimensions)
			error("too many parameters");
	}
	(void) snprintf(concatbuf, sizeof(concatbuf), "_%s", cf->symname);
	C_cal(concatbuf);
	C_asp((arith)fcnsize(cf));
	fcnindex--;
}



void check_undefined_fcns(void)
{
	Symbol *s;

	for (s = firstsym; s; s = s->nextsym)
		if (s->isfunction == 2)
			error("Function not declared");
}



int fcnend(int parmcount)
{
	int type;
	Symbol *cf;
	static char concatbuf[50]; /* NEW */

	if (fcnindex < 0)
		return DOUBLETYPE;
	cf = fcntable[fcnindex];
	if (!cf) {
		fcnindex--;
		return DOUBLETYPE;
	}
	/* check number of arguments (only once definition has been seen) */
	if (cf->isfunction == 1) {
		if ( parmcount <cf->dimensions)
			error("not enough parameters");
		if ( parmcount >cf->dimensions)
			error("too many parameters");
	}
	(void) snprintf(concatbuf, sizeof(concatbuf), "_%s", cf->symname);
	C_cal(concatbuf);
	C_asp((arith)fcnsize(cf));
        C_lfr((arith) typestring(cf->symtype));
	type= cf->symtype;
	fcnindex--;
	return(type);
}



void callparm(int ind,int type)
{
	Symbol *cf;

	if ( fcnindex < 0) {
		error("unexpected parameter");
		return;
	}
	cf = fcntable[fcnindex];
	if (!cf)
		return;
	if (cf->isfunction == 2 || cf->isfunction == 4) {
		if (ind >= MAXDIMENSIONS) {
			error("too many parameters");
			return;
		}
		if (ind >= cf->dimensions) {
			cf->dimlimit[ind] = (type == STRINGTYPE) ? STRINGTYPE : DOUBLETYPE;
			cf->dimensions = ind + 1;
		}
		conversion(type, cf->dimlimit[ind]);
		return;
	}
	if ( ind >= cf->dimensions)
		error("too many parameters");
	else 
		conversion(type,cf->dimlimit[ind]);
}
