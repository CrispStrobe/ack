/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */
/* EVALUATION OF BINARY OPERATORS */

#include	"Lpars.h"
#include	"arith.h"
#include	"ch3bin.h"
#include	"skip.h"
#include	"error.h"

void ch3bin(arith *pval, int *pis_uns, int oper, arith val, int is_uns)
{
	if (is_uns) *pis_uns = 1;
	switch (oper)	{
	case '/':
		if (val == 0) {
			error("/ by 0");
			break;
		}
		if (*pis_uns) {
			*pval = (arith)((unsigned arith)*pval / (unsigned arith)val);
		}
		else if (*pval == arith_sign && val == -1) {
			*pval = arith_sign;
		}
		else {
			*pval = *pval / val;
		}
		break;
	case '%':
		if (val == 0) {
			error("%% by 0");
			break;
		}
		if (*pis_uns) {
			*pval = (arith)((unsigned arith)*pval % (unsigned arith)val);
		}
		else if (*pval == arith_sign && val == -1) {
			*pval = 0;
		}
		else {
			*pval = *pval % val;
		}
		break;
	case '*':
		*pval = (arith)((unsigned arith)*pval * (unsigned arith)val);
		break;
	case '+':
		*pval = (arith)((unsigned arith)*pval + (unsigned arith)val);
		break;
	case '-':
		*pval = (arith)((unsigned arith)*pval - (unsigned arith)val);
		break;
	case LEFT:
		if (val < 0 || (unsigned arith)val >= arith_size * 8) {
			*pval = 0;
		}
		else {
			*pval = (arith)((unsigned arith)*pval << (unsigned int)val);
		}
		break;
	case RIGHT:
		if (val == 0) break;
		if (val < 0 || (unsigned arith)val >= arith_size * 8) {
			*pval = (!*pis_uns && *pval < 0) ? -1 : 0;
		}
		else if (*pis_uns) {
			*pval = (arith)((unsigned arith)*pval >> (unsigned int)val);
		}
		else {
			*pval = *pval >> (unsigned int)val;
		}
		break;
	case '<':
		{	arith tmp = *pval; *pval = val; val = tmp; }
		/* fall through */
	case '>':
		if (*pis_uns) {
			*pval = (unsigned arith) *pval > (unsigned arith) val;
		}
		else	*pval = (*pval > val);
		break;
	case LESSEQ:
		{	arith tmp = *pval; *pval = val; val = tmp; }
		/* fall through */
	case GREATEREQ:
		if (*pis_uns) {
			*pval = (unsigned arith) *pval >= (unsigned arith) val;
		}
		else	*pval = (*pval >= val);
		break;
	case EQUAL:
		*pval = (*pval == val);
		break;
	case NOTEQUAL:
		*pval = (*pval != val);
		break;
	case '&':
		*pval = *pval & val;
		break;
	case '^':
		*pval = *pval ^ val;
		break;
	case '|':
		*pval = *pval | val;
		break;
	case AND:
		*pval = (*pval && val);
		break;
	case OR:
		*pval = (*pval || val);
		break;
	case ',':
		*pis_uns = is_uns;
		*pval = val;
		break;
	}
}
