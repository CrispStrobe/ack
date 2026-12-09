/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory,
 *  in the file "Copyright".
 *
 */
#ifndef __GENCODE_H_INCLUDED__
#define __GENCODE_H_INCLUDED__

#include "symbols.h"


/*--------------------------- Utilities -----------------------*/

/** Return a global value identifier used for code generation */
extern int genlabel(void);


/*-------------------------- Code generation ---------------------*/

/** Emit a label definition and return the label identifier generated. */
extern int genemlabel(void);


void newemblock(int nr);
void newblock(int nr);
void datastmt(void);
void datatable(void);
void datprintf(const char* fmt, ...);
/* ERROR and exception handling */
void exceptstmt(int lab);
void errorstmt(int exprtype);
/* BASIC IO */
void openstmt(int recsize);
void printstmt(int exprtype);
void zone(int i);
void writestmt(int exprtype, int comma);
void restore(int lab);
void prompt(int qst);
void linestmt(int type);
void readelm(int type);
/* Swap exchanges the variable values */
void swapstmt(int ltype,int rtype);
void setchannel(int val);
int ifstmt(int type);
int thenpart(int elselab);
void elsepart(int lab);
void forinit(Symbol *s);
void forexpr(int type);
void forlimit(int type);
void forstep(int type);
void nextstmt(Symbol *s);
void pokestmt(int type1,int type2);
void whilestart(void);
void whiletst(int exprtype);
void wend(void);
/* DO..LOOP, EXIT, block IF..ELSEIF..ELSE..END IF, and DEC CHANGE */
extern int block_if_depth;
void dostart(void);
void dowhile(int exprtype);
void dountil(int exprtype);
void exitdo(void);
void exitfor(void);
void loopend(void);
void loopwhile(int exprtype);
void loopuntil(int exprtype);
void blockifstart(int exprtype);
void blockelseif_pre(void);
void blockelseif_post(int exprtype);
void blockelse(void);
void blockendif(void);
void selectstart(int exprtype);
void selectcase_pre(void);
void select_load(void);
void select_match_op(int exprtype, int op);
int select_range_lo(int exprtype);
void select_range_hi(int exprtype, int skip_hi);
void selectcase_post(void);
void selectelse(void);
void selectend(void);
void changestmt(Symbol *s1, Symbol *s2);
/* generate code for the final version */
void prologcode(void);
void prolog2(void);
void epilogcode(void);
void setchannel(int val);


#endif /* __GENCODE_H_INCLUDED__ */
