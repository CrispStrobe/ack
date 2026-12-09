/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include "bem.h"
#include "graph.h"
#include "eval.h"
#include "util.h"
#include "gencode.h"

#ifndef NORCSID
static char rcs_id[] = "$Id$" ;
#endif


/* Here we find all routines dealing with pure EM code generation */

static int	emlabel=1;
label	err_goto_label;
/* ON ERROR GOTO <line> occurs: main needs the setjmp for _trap's longjmp */
static int	trap_used;
static label	trap_setup_label, body_label;



int genlabel(void)
{
	 return(emlabel++);
}



int genemlabel(void)
{
	int l;

	l=genlabel();
	C_df_dlb((label)l);
	return(l);
}





int tronoff=0;
void newemblock(int nr)
{
	C_df_ilb((label)currline->emlabel);
	C_lin((arith)nr);
	if ( tronoff || traceflag) {
		C_loc((arith)nr);
		C_cal("_trace");
		C_asp((arith)BEMINTSIZE);
	}
}





/* Handle data statements */
List	*datalist=0;
void datastmt(void)
{
	List *l,*l1;


	/* NOSTRICT */ l= (List *) salloc(sizeof(List));
	l->linenr= currline->linenr;
	if ( datalist==0) 
	{
		datalist=l;
	} else {
		l1= datalist;
		while (l1->nextlist) l1= l1->nextlist;
		l1->nextlist=l;
	}

}



/* The text of the DATA statements, one line per statement; emitted as
 * _datatext by datatable(), the runtime reads it (lib/read.c). */
static char	*dattext;
static size_t	datlen, datsize;

void datprintf(const char* fmt, ...)
{
	va_list ap;
	int n;

	va_start(ap, fmt);
	n = vsnprintf((char *)0, 0, fmt, ap);
	va_end(ap);
	if (datlen + n + 1 > datsize) {
		datsize = (datlen + n + 1) * 2;
		dattext = realloc(dattext, datsize);
		if (!dattext) fatal("out of memory");
	}
	va_start(ap, fmt);
	vsnprintf(dattext + datlen, n + 1, fmt, ap);
	va_end(ap);
	datlen += n;
}

void datatable(void)
{
	List *l;
	int line=0;
	const char *p = dattext ? dattext : "";
	size_t rem = datlen + 1;

	/* called at end to generate the DATA text and its seek table */
	C_exa_dnam("_datatext");
	C_df_dnam("_datatext");
	/* Emit in bounded chunks so legacy code generators such as pdpv7/cg
	 * do not overflow their string buffer on large DATA blocks. */
	while (rem > 0)
	{
		size_t chunk = rem > 120 ? 120 : rem;
		C_rom_scon((char *)p, (arith)chunk);
		p += chunk;
		rem -= chunk;
	}
	C_exa_dnam("_seektab");
	C_df_dnam("_seektab");       /* VRAAGTEKEN */
	l= datalist;
	while (l)
	{
		C_rom_cst((arith)(l->linenr));
		C_rom_cst((arith)(line++));
		l= l->nextlist;
	}
	C_rom_cst((arith)0);
	C_rom_cst((arith)0);
}



/* ERROR and exception handling */
void exceptstmt(int lab)
{
	/* exceptions to subroutines are supported only */
	extern int gosubcnt;
	List	*l;

	if (lab == 0)
	{
		/* ON ERROR GOTO 0 disables the active error handler */
		C_loc((arith)0);
		C_cal("_trpset");
		C_asp((arith)BEMINTSIZE);
		return;
	}
	trap_used = 1;
	C_loc((arith)gosubcnt);
	l= (List *) gosublabel();
	l->emlabel= gotolabel(lab);
	C_cal("_trpset");
	C_asp((arith)BEMINTSIZE);
}



void errorstmt(int exprtype)
{
	/* convert expression to a valid error number */
	/* obtain the message and print it */
	C_cal("error");
	C_asp((arith)typesize(exprtype));
}



/* BASIC IO */
void openstmt(int recsize)
{
	C_loc((arith)recsize);
	C_cal("_opnchn");
	C_asp((arith)(2*BEMPTRSIZE+BEMINTSIZE));
}



void printstmt(int exprtype)
{
	switch(exprtype)
	{
		case INTTYPE:
			C_cal("_prinum");
			C_asp((arith)typestring(INTTYPE));
			break;
		case FLOATTYPE:
		case DOUBLETYPE:
			C_cal("_prfnum");
			C_asp((arith)typestring(DOUBLETYPE));
			break;
		case STRINGTYPE:
			C_cal("_prstr");
			C_asp((arith)BEMPTRSIZE);
			break;
		case 0:	/* result of tab function etc */
			break;
		default:
			error("printstmt:unexpected");
	}
}



void zone(int i)
{
	if ( i) C_cal("_zone");
}



void writestmt(int exprtype, int comma)
{
	if ( comma) C_cal("_wrcomma");

	switch(exprtype)
	{
		case INTTYPE:
			C_cal("_wrint");
			break;
		case FLOATTYPE:
		case DOUBLETYPE:
			C_cal("_wrflt");
			break;
		case STRINGTYPE:
			C_cal("_wrstr");
			break;
		default:
			error("printstmt:unexpected");
	}
	C_asp((arith)BEMPTRSIZE);
}



void restore(int lab)
{
	/* save this information too */

	C_loc((arith)0);
	C_cal("_setchan");
	C_asp((arith)BEMINTSIZE);
	C_loc((arith)lab);
	C_cal("_restore");
	C_asp((arith)BEMINTSIZE);
}



void prompt(int qst)
{
	setchannel(-1);
	C_cal("_prstr");
	C_asp((arith)BEMPTRSIZE);
	if (qst) C_cal("_qstmark");
}



void linestmt(int type)
{
	if ( type!= STRINGTYPE)
		error("String variable expected");
	C_cal("_rdline");
	C_asp((arith)BEMPTRSIZE);
}



void readelm(int type)
{
	switch(type)
	{
		case INTTYPE:
			C_cal("_readint");
			break;
		case FLOATTYPE:
		case DOUBLETYPE:
			C_cal("_readflt");
			break;
		case STRINGTYPE:
			C_cal("_readstr");
			break;
		default:
			error("readelm:unexpected type");
	}
	C_asp((arith)BEMPTRSIZE);
}



/* Swap exchanges the variable values */
void swapstmt(int ltype,int rtype)
{
	if ( ltype!= rtype)
		error("Type mismatch");
	else
		switch(ltype)
		{
			case INTTYPE:
				C_cal("_intswap");
				break;
			case FLOATTYPE:
			case DOUBLETYPE:
				C_cal("_fltswap");
				break;
			case STRINGTYPE:
				C_cal("_strswap");
				break;
			default:
				error("swap:unexpected");
		}

	C_asp((arith)(2*BEMPTRSIZE));
}



/* input/output handling */
void setchannel(int val)
{
	/* obtain file descroption */
	C_loc((arith)val);
	C_cal("_setchan");
	C_asp((arith)BEMINTSIZE);
}



/* The if-then-else statements */
int ifstmt(int type)
{
	/* This BASIC follows the True= -1 rule */
	int nr;

	nr= genlabel();
	if ( type == INTTYPE)
		C_zeq((label)nr);
	else	
		if ( type == FLOATTYPE || type == DOUBLETYPE )
		{
			C_lae_dnam("fltnull",(arith)0);
			C_loi((arith)BEMFLTSIZE);
			C_cmf((arith)BEMFLTSIZE);
			C_zeq((label)nr);
		}
		else error("Integer or Float expected");

	return(nr);
}



int thenpart(int elselab)
{
	int nr;

	nr=genlabel();
	C_bra((label)nr);
	C_df_ilb((label)elselab);
	return(nr);
}



void elsepart(int lab)
{
	C_df_ilb((label)lab);
}



/* generate code for the for-statement */
#define MAXFORDEPTH 20

struct FORSTRUCT{
	Symbol	*loopvar;	/* loop variable */
	int	initaddress;
	int	limitaddress;
	int	stepaddress;
	int	fortst;		/* variable limit test */
	int	forinc;		/* variable increment code */
	int	forout;		/* end of loop */
} fortable[MAXFORDEPTH];

int	forcnt= -1;



void forinit(Symbol *s)
{
	int type;
	struct FORSTRUCT *f;

	if (!s) {
		error("Illegal loop variable");
		forcnt++;
		if (forcnt >= 0 && forcnt < MAXFORDEPTH)
			fortable[forcnt].loopvar = 0;
		return;
	}
	dcltype(s);
	type= s->symtype;
	forcnt++;
	if ( (type!=INTTYPE && type!=FLOATTYPE && type!=DOUBLETYPE) ||
	    s->dimensions)
		error("Illegal loop variable");
	if ( forcnt >=MAXFORDEPTH)
		error("too many for statements");
	else {
		f=fortable+forcnt; 
		f->loopvar=s;
		f->fortst=genlabel();
		f->forinc=genlabel();
		f->forout=genlabel();
		/* generate space for temporary objects */
		f->initaddress= dclspace(type);
		f->limitaddress= dclspace(type);
		f->stepaddress= dclspace(type);
	}
}



void forexpr(int type)
{
	/* save start value of loop variable in a save place*/
	/* to avoid clashing with final value and step expression */
	int result;

	if (forcnt < 0 || forcnt >= MAXFORDEPTH || !fortable[forcnt].loopvar)
		return;
	result= fortable[forcnt].loopvar->symtype;
	conversion(type,result);
	storevar(fortable[forcnt].initaddress, result);
}



void forlimit(int type)
{
	/* save the limit value too*/
	int result;

	if (forcnt < 0 || forcnt >= MAXFORDEPTH || !fortable[forcnt].loopvar)
		return;
	result= fortable[forcnt].loopvar->symtype;
	conversion(type,result);
	storevar(fortable[forcnt].limitaddress, result);
}



static void forinttest(struct FORSTRUCT *f, int address)
{
	int descending, done;

	descending=genlabel();
	done=genlabel();
	/* Like _forsgn(), a zero step takes the ascending path. Compare the
	 * signed words directly: multiplying by -1 cannot represent -INT_MIN,
	 * and converting to double needlessly requires floating-point support.
	 */
	C_lae_dlb((label)f->stepaddress,(arith)0);
	loadvar(INTTYPE);
	C_zlt((label)descending);
	C_lae_dlb((label)address,(arith)0);
	loadvar(INTTYPE);
	C_lae_dlb((label)f->limitaddress,(arith)0);
	loadvar(INTTYPE);
	C_bgt((label)f->forout);
	C_bra((label)done);
	C_df_ilb((label)descending);
	C_lae_dlb((label)address,(arith)0);
	loadvar(INTTYPE);
	C_lae_dlb((label)f->limitaddress,(arith)0);
	loadvar(INTTYPE);
	C_blt((label)f->forout);
	C_df_ilb((label)done);
}



void forskipped(struct FORSTRUCT *f)
{
	int type;

	type= f->loopvar->symtype;
	if (type == INTTYPE) {
		forinttest(f, f->initaddress);
		return;
	}
	/* evaluate lower bound times sign of step */
	C_lae_dlb((label)f->initaddress,(arith)0);
	loadvar(type);
	conversion(type,DOUBLETYPE);
	C_lae_dlb((label)f->stepaddress,(arith)0);
	loadvar(type);
	conversion(type,DOUBLETYPE);
	C_cal("_forsgn");
	C_asp((arith)BEMFLTSIZE);
	C_lfr((arith)BEMINTSIZE);
	conversion(INTTYPE,DOUBLETYPE);
	C_mlf((arith)BEMFLTSIZE);
	/* evaluate higher bound times sign of step */
	C_lae_dlb((label)f->limitaddress,(arith)0);
	loadvar(type);
	conversion(type,DOUBLETYPE);
	C_lae_dlb((label)f->stepaddress,(arith)0);
	loadvar(type);
	conversion(type,DOUBLETYPE);
	C_cal("_forsgn");
	C_asp((arith)BEMFLTSIZE);
	C_lfr((arith)BEMINTSIZE);
	conversion(INTTYPE,DOUBLETYPE);
	C_mlf((arith)BEMFLTSIZE);
	/* skip condition */
	C_cmf((arith)BEMFLTSIZE);
	C_zgt((label)f->forout);
}



void forstep(int type)
{
	int result;
	int varaddress;
	struct FORSTRUCT *f;

	if (forcnt < 0 || forcnt >= MAXFORDEPTH || !fortable[forcnt].loopvar)
		return;
	f= fortable+forcnt;
	result= f->loopvar->symtype;
	varaddress= f->loopvar->symalias;
	if (varaddress <= 0)
		return;
	conversion(type,result);
	storevar(f->stepaddress, result);
	/* all information available, generate for-loop head */
	/* test for ingoring loop */
	forskipped(f);
	/* set initial value */
	C_lae_dlb((label)f->initaddress,(arith)0);
	loadvar(result);
	C_lae_dlb((label)varaddress,(arith)0);
	C_sti((arith)typestring(result));
	C_bra((label)f->fortst);
	/* increment loop variable */
	C_df_ilb((label)f->forinc);
	C_lae_dlb((label)varaddress,(arith)0);
	loadvar(result);
	C_lae_dlb((label)f->stepaddress,(arith)0);
	loadvar(result);
	if (result == INTTYPE)
		C_adi((arith)BEMINTSIZE);
	else	C_adf((arith)BEMFLTSIZE);
	C_lae_dlb((label)varaddress,(arith)0);
	C_sti((arith)typestring(result));
	/* test boundary */
	C_df_ilb((label)f->fortst);
	if (result == INTTYPE) {
		forinttest(f, varaddress);
		return;
	}
	C_lae_dlb((label)varaddress,(arith)0);
	loadvar(result);
        /* Start of NEW code */
	C_lae_dlb((label)f->stepaddress,(arith)0); 
	loadvar(result);                           
	conversion(result,DOUBLETYPE);            
	C_cal("_forsgn");                           
	C_asp((arith)BEMFLTSIZE);               
	C_lfr((arith)BEMINTSIZE);              
	conversion(INTTYPE,result);           
	if ( result == INTTYPE )
		C_mli((arith)BEMINTSIZE);
	else	C_mlf((arith)BEMFLTSIZE);    
        /* End of NEW code */
	C_lae_dlb((label)f->limitaddress,(arith)0);
	loadvar(result);
        /* Start NEW code */
	C_lae_dlb((label)f->stepaddress,(arith)0); 
	loadvar(result);                    
	conversion(result,DOUBLETYPE);     
	C_cal("_forsgn");                    
	C_asp((arith)BEMFLTSIZE);        
	C_lfr((arith)BEMINTSIZE);       
	conversion(INTTYPE,result);    
	if ( result == INTTYPE )
		C_mli((arith)BEMINTSIZE);
	else	C_mlf((arith)BEMFLTSIZE);
        /* End NEW code */
	if (result == INTTYPE)
		C_cmi((arith)BEMINTSIZE);
	else	C_cmf((arith)BEMFLTSIZE);
	C_zgt((label)f->forout);
}



void nextstmt(Symbol *s)
{
	if (forcnt >= MAXFORDEPTH) {
		error("NEXT without FOR");
		forcnt--;
	}
	else if (forcnt < 0 || !fortable[forcnt].loopvar ||
	    (s && s!= fortable[forcnt].loopvar))
		error("NEXT without FOR");
	else {
		/* address of variable is on top of stack ! */
		C_bra((label)fortable[forcnt].forinc);
		C_df_ilb((label)fortable[forcnt].forout);
		forcnt--;
	}
}



void pokestmt(int type1,int type2)
{
	conversion(type1,INTTYPE);
	conversion(type2,INTTYPE);
	C_asp((arith)(2*BEMINTSIZE));
}



/* generate code for the while statement */
#define MAXDEPTH 20

int	whilecnt, whilelabels[MAXDEPTH][2]; /*0=head,1=out */

void whilestart(void)
{
	whilecnt++;
	if ( whilecnt==MAXDEPTH)
		fatal("too many nestings");
	/* gendummy label in graph */
	newblock(-1);
	whilelabels[whilecnt][0]= currline->emlabel;
	whilelabels[whilecnt][1]= genlabel();
	C_df_ilb((label)whilelabels[whilecnt][0]);
}



void whiletst(int exprtype)
{
	/* test expression type */
	conversion(exprtype,INTTYPE);
	C_zeq((label)whilelabels[whilecnt][1]);
}



void wend(void)
{
	if ( whilecnt<1)
		error("not part of while statement");
	else {
		C_bra((label)whilelabels[whilecnt][0]);
		C_df_ilb((label)whilelabels[whilecnt][1]);
		whilecnt--;
	}
}



/* generate code for DO [WHILE|UNTIL] ... LOOP [WHILE|UNTIL] and EXIT */
static int docnt, dolabels[MAXDEPTH][2]; /* 0=head, 1=out */

void dostart(void)
{
	docnt++;
	if (docnt >= MAXDEPTH)
		fatal("too many nested DO loops");
	newblock(-1);
	dolabels[docnt][0] = currline->emlabel;
	dolabels[docnt][1] = genlabel();
	C_df_ilb((label)dolabels[docnt][0]);
}

void dowhile(int exprtype)
{
	conversion(exprtype, INTTYPE);
	C_zeq((label)dolabels[docnt][1]);
}

void dountil(int exprtype)
{
	conversion(exprtype, INTTYPE);
	C_zne((label)dolabels[docnt][1]);
}

void exitdo(void)
{
	if (docnt < 1)
		error("EXIT DO outside DO loop");
	else
		C_bra((label)dolabels[docnt][1]);
}

void exitfor(void)
{
	if (forcnt < 0)
		error("EXIT FOR outside FOR loop");
	else if (forcnt < MAXFORDEPTH)
		C_bra((label)fortable[forcnt].forout);
}

void loopend(void)
{
	if (docnt < 1)
		error("LOOP without DO");
	else {
		C_bra((label)dolabels[docnt][0]);
		C_df_ilb((label)dolabels[docnt][1]);
		docnt--;
	}
}

void loopwhile(int exprtype)
{
	if (docnt < 1)
		error("LOOP without DO");
	else {
		conversion(exprtype, INTTYPE);
		C_zne((label)dolabels[docnt][0]);
		C_df_ilb((label)dolabels[docnt][1]);
		docnt--;
	}
}

void loopuntil(int exprtype)
{
	if (docnt < 1)
		error("LOOP without DO");
	else {
		conversion(exprtype, INTTYPE);
		C_zeq((label)dolabels[docnt][0]);
		C_df_ilb((label)dolabels[docnt][1]);
		docnt--;
	}
}



/* generate code for block IF ... ELSEIF ... ELSE ... END IF */
#define MAXIFDEPTH 32
int block_if_depth = 0;
static struct {
	int nextlab;
	int endlab;
	int has_else;
} ifstack[MAXIFDEPTH];

void blockifstart(int exprtype)
{
	int nextlab = ifstmt(exprtype);
	if (block_if_depth >= MAXIFDEPTH)
		fatal("too many nested block IF statements");
	ifstack[block_if_depth].nextlab = nextlab;
	ifstack[block_if_depth].endlab = genlabel();
	ifstack[block_if_depth].has_else = 0;
	block_if_depth++;
}

void blockelseif_pre(void)
{
	if (block_if_depth < 1) {
		error("ELSEIF without IF");
		return;
	}
	C_bra((label)ifstack[block_if_depth - 1].endlab);
	C_df_ilb((label)ifstack[block_if_depth - 1].nextlab);
}

void blockelseif_post(int exprtype)
{
	if (block_if_depth < 1)
		return;
	ifstack[block_if_depth - 1].nextlab = ifstmt(exprtype);
}

void blockelse(void)
{
	if (block_if_depth < 1) {
		error("ELSE without IF");
		return;
	}
	C_bra((label)ifstack[block_if_depth - 1].endlab);
	C_df_ilb((label)ifstack[block_if_depth - 1].nextlab);
	ifstack[block_if_depth - 1].has_else = 1;
}

void blockendif(void)
{
	if (block_if_depth < 1) {
		error("END IF without IF");
		return;
	}
	block_if_depth--;
	if (!ifstack[block_if_depth].has_else)
		C_df_ilb((label)ifstack[block_if_depth].nextlab);
	C_df_ilb((label)ifstack[block_if_depth].endlab);
}

/* generate code for SELECT CASE ... CASE ... CASE ELSE ... END SELECT */
#define MAXSELDEPTH 32
static int sel_depth = 0;
static int sel_seq = 0;
static struct {
	Symbol *sym;
	int type;
	int nextlab;
	int bodylab;
	int endlab;
	int has_case;
	int has_else;
} selstack[MAXSELDEPTH];

void selectstart(int exprtype)
{
	char nbuf[32];
	Symbol *s;

	if (sel_depth >= MAXSELDEPTH)
		fatal("too many nested SELECT CASE statements");
	if (exprtype == STRINGTYPE)
		sprintf(nbuf, "_sel%d$", ++sel_seq);
	else
		sprintf(nbuf, "_sel%d", ++sel_seq);
	s = srchsymbol(nbuf);
	s->symtype = exprtype;
	dcltype(s);
	storevar(s->symalias, exprtype);
	selstack[sel_depth].sym = s;
	selstack[sel_depth].type = exprtype;
	selstack[sel_depth].nextlab = 0;
	selstack[sel_depth].bodylab = 0;
	selstack[sel_depth].endlab = genlabel();
	selstack[sel_depth].has_case = 0;
	selstack[sel_depth].has_else = 0;
	sel_depth++;
}

void selectcase_pre(void)
{
	if (sel_depth < 1) {
		error("CASE without SELECT CASE");
		return;
	}
	if (selstack[sel_depth - 1].has_case) {
		C_bra((label)selstack[sel_depth - 1].endlab);
		C_df_ilb((label)selstack[sel_depth - 1].nextlab);
	}
	selstack[sel_depth - 1].has_case = 1;
	selstack[sel_depth - 1].bodylab = genlabel();
	selstack[sel_depth - 1].nextlab = genlabel();
}

void select_load(void)
{
	Symbol *s;
	int t;
	if (sel_depth < 1)
		return;
	s = selstack[sel_depth - 1].sym;
	t = selstack[sel_depth - 1].type;
	C_lae_dlb((label)s->symalias, (arith)0);
	C_loi((arith)typestring(t));
}

void select_match_op(int exprtype, int op)
{
	if (sel_depth < 1)
		return;
	relop(selstack[sel_depth - 1].type, exprtype, op);
	C_zne((label)selstack[sel_depth - 1].bodylab);
}

int select_range_lo(int exprtype)
{
	int skip_hi = genlabel();
	if (sel_depth < 1)
		return skip_hi;
	relop(selstack[sel_depth - 1].type, exprtype, GESYM);
	C_zeq((label)skip_hi);
	return skip_hi;
}

void select_range_hi(int exprtype, int skip_hi)
{
	if (sel_depth < 1)
		return;
	relop(selstack[sel_depth - 1].type, exprtype, LESYM);
	C_zne((label)selstack[sel_depth - 1].bodylab);
	C_df_ilb((label)skip_hi);
}

void selectcase_post(void)
{
	if (sel_depth < 1)
		return;
	C_bra((label)selstack[sel_depth - 1].nextlab);
	C_df_ilb((label)selstack[sel_depth - 1].bodylab);
}

void selectelse(void)
{
	if (sel_depth < 1) {
		error("CASE ELSE without SELECT CASE");
		return;
	}
	if (selstack[sel_depth - 1].has_case) {
		C_bra((label)selstack[sel_depth - 1].endlab);
		C_df_ilb((label)selstack[sel_depth - 1].nextlab);
	}
	selstack[sel_depth - 1].has_case = 1;
	selstack[sel_depth - 1].has_else = 1;
}

void selectend(void)
{
	if (sel_depth < 1) {
		error("END SELECT without SELECT CASE");
		return;
	}
	sel_depth--;
	if (selstack[sel_depth].has_case && !selstack[sel_depth].has_else)
		C_df_ilb((label)selstack[sel_depth].nextlab);
	C_df_ilb((label)selstack[sel_depth].endlab);
}



/* DEC BASIC-PLUS CHANGE A$ TO A1 / CHANGE A1 TO A$ */
static void loadarrbase(Symbol *s)
{
	if (s->dimensions == 0)
	{
		s->dimensions = 1;
		defarray(s);
	}
	C_lae_dlb((label)s->symalias, (arith)0);
	if (s->isdynamic)
		C_loi((arith)BEMPTRSIZE);
}

void changestmt(Symbol *s1, Symbol *s2)
{
	if (!s1 || !s2)
		return;
	if (s1->symtype == STRINGTYPE)
	{
		int isint;
		dcltype(s1);
		if (s2->dimensions == 0) { s2->dimensions = 1; defarray(s2); }
		isint = (s2->symtype == INTTYPE);
		/* _chg_s2a(String *s, void *arr, int isint) pushed right-to-left */
		C_loc((arith)isint);
		loadarrbase(s2);
		C_lae_dlb((label)s1->symalias, (arith)0);
		C_loi((arith)BEMPTRSIZE);
		C_cal("_chg_s2a");
		C_asp((arith)(2 * BEMPTRSIZE + BEMINTSIZE));
	}
	else if (s2->symtype == STRINGTYPE)
	{
		int isint;
		dcltype(s2);
		if (s1->dimensions == 0) { s1->dimensions = 1; defarray(s1); }
		isint = (s1->symtype == INTTYPE);
		/* _chg_a2s(void *arr, int isint, String **sp) pushed right-to-left */
		C_lae_dlb((label)s2->symalias, (arith)0);
		C_loc((arith)isint);
		loadarrbase(s1);
		C_cal("_chg_a2s");
		C_asp((arith)(2 * BEMPTRSIZE + BEMINTSIZE));
	}
	else
		error("CHANGE requires one string and one numeric array");
}



/* generate code for the final version */
void prologcode(void)
{
	/* Generate only the runtime storage that emitted code references.
	 * The historical dummy2 and runtime tronoff slots were never read. */
	C_df_dnam("fltnull");
	C_con_cst((arith)0);
	C_con_cst((arith)0);
	C_con_cst((arith)0);
	C_con_cst((arith)0);
	/* NEW variable we make */
	C_df_dnam("dummy3");
	C_bss_dnam((arith)BEMPTRSIZE,"dummy3",(arith)0,0);
	C_df_dnam("dummy1");
	C_con_cst((arith)0);
	C_con_cst((arith)0);
	C_con_cst((arith)0);
	C_con_cst((arith)0);
        C_exa_dnam("_iomode");
        C_df_dnam("_iomode");
        C_rom_scon("O",(arith)2); 
	C_exa_dnam("_errsym");
	C_exa_dnam("_erlsym");
}



void prolog2(void)
{
	err_goto_label = genlabel();
	C_exp("main");
	C_pro("main",(arith)0);
	C_ms_par((arith)0);
	/* Trap handling */
	C_cal("_ini_trp");
	/* The setjmp for ON ERROR GOTO is generated at the end (trapsetup),
	 * when it is known whether the program has one: a program without
	 * links neither setjmp/longjmp nor the dispatch through "returns". */
	trap_setup_label = genlabel();
	body_label = genlabel();
	C_bra(trap_setup_label);
	C_df_ilb(body_label);
}



static void trapsetup(void)
{
	extern int gosubcnt, return_used;
	label l = genlabel(), l2, l3;

	C_df_ilb(trap_setup_label);
	/* Also with a GOSUB but no RETURN: then only this dispatch reaches the
	 * GOSUB return points, as before the setjmp was made conditional. */
	if (trap_used || (gosubcnt > 1 && !return_used))
	{
		l2 = genemlabel();
		C_rom_ilb(l);
		C_lae_dlb(l2, (arith) 0);
		C_loi((arith) BEMPTRSIZE);
		C_loc((arith)0); /* __setjmp(env, savemask): savemask 0 */
		C_exa_dnam("trpbuf");
		C_lae_dnam("trpbuf",(arith)0);
		C_cal("__setjmp");
		C_df_ilb(l);
		C_asp((arith)(BEMPTRSIZE+BEMINTSIZE+BEMPTRSIZE));
		C_lfr((arith)BEMINTSIZE);
		C_dup((arith)BEMINTSIZE);
		l3 = genlabel();
		C_zeq(l3);
		C_lae_dnam("returns",(arith)0);
		C_csa((arith)BEMINTSIZE);
		C_df_ilb(l3);
		C_asp((arith)BEMINTSIZE);
	}
	C_bra(body_label);
}



void epilogcode(void)
{
	/* finalization code */
	int nr;
	while (forcnt >= 0) {
		error("FOR without NEXT");
		if (forcnt < MAXFORDEPTH)
			C_df_ilb((label)fortable[forcnt].forout);
		forcnt--;
	}
	while (whilecnt >= 1) {
		error("WHILE without WEND");
		if (whilecnt < MAXDEPTH)
			C_df_ilb((label)whilelabels[whilecnt][1]);
		whilecnt--;
	}
	while (docnt >= 1) {
		error("DO without LOOP");
		if (docnt < MAXDEPTH)
			C_df_ilb((label)dolabels[docnt][1]);
		docnt--;
	}
	while (block_if_depth >= 1) {
		warning("IF without END IF");
		blockendif();
	}
	nr= genlabel();
	C_bra((label)nr);
	/* not at the very end: the global optimizer expects the last block of
	 * a procedure to be reached by falling through, not to end in a branch */
	trapsetup();
	genreturns();
	C_df_ilb((label)nr);
	datatable(); /* NEW */
	C_loc((arith)0);
	C_cal("_hlt");
	C_df_ilb(err_goto_label);
	C_cal("_goto_err");
	C_end((arith)0);
}
