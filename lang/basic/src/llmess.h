/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */

#include <stdio.h>
#include "tokentab.h"
#include "system.h"

/* Mod van gertjan */
extern int LLsymb;
extern int toknum;


void error_char(char *format,char ch)
{
	extern int listing,errorcnt;
	extern int basicline;

	if ( !listing ) fprintf(stderr, "LINE %d:",basicline);
	fprintf(stderr, format,ch);
	errorcnt++;
}



void error_string(char* format,char* str)
{
	extern int listing,errorcnt;
	extern int basicline;

	if ( !listing ) fprintf(stderr, "LINE %d:",basicline);
	fprintf(stderr, format,str);
	errorcnt++;
}



void LLmessage(int insertedtok )
{
    if ( insertedtok < 0 ) {
	error("Fatal stack overflow\n");
	C_close();
	exit(1);
    }

    if ( insertedtok == 0 ) 
	if ( LLsymb < 256 )
	    error_char("%c deleted\n", (char)LLsymb);
	else if ( LLsymb <= LL_MAXTOKNO )
	    error_string("%s deleted\n", tokentab[ LLsymb-256 ]);
	else
	    error_string("%s deleted\n", "TOKEN");
    else {
	if ( insertedtok < 256 )
	    error_char("%c inserted\n", (char)insertedtok);
	else if ( insertedtok <= LL_MAXTOKNO )
	    error_string("%s inserted\n", tokentab[ insertedtok-256 ]);
	else
	    error_string("%s inserted\n", "TOKEN");
	if (LLsymb > 0) {
	    toknum = LLsymb;
	    aside_yylval = yylval;
	    aside_ival = ival;
	    aside_dval = dval;
	    aside_sval = sval;
	}
	LLsymb = insertedtok;
	switch (insertedtok) {
	    case IDENTIFIER:
	    case SUBID:
	    case DYNARRAYID:
		yylval.Sptr = srchsymbol("_err_id");
		break;
	    case FUNCTID:
		yylval.Sptr = srchsymbol("fn_err");
		break;
	    case STRVALUE:
		sval = "";
		yylval.cptr = sval;
		break;
	    case INTVALUE:
		ival = 0;
		yylval.integer = 0;
		break;
	    case FLTVALUE:
	    case DBLVALUE:
		dval = "0.0";
		yylval.cptr = dval;
		break;
	    case FUNCTION:
		yylval.integer = ABSSYM;
		break;
	    case RELOP:
		yylval.integer = '=';
		break;
	    case BOOLOP:
		yylval.integer = ANDSYM;
		break;
	    case UNARYSYM:
		yylval.integer = '-';
		break;
	}
    }
}
