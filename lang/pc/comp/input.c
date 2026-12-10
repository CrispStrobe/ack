/* I N S T A N T I A T I O N   O F   I N P U T   P A C K A G E */

#include    <stdlib.h>
#include    <stdio.h>
#include    <string.h>
#include    "parameters.h"
#include	"f_info.h"
struct f_info	file_info;
#include	"input.h"
#include	<em_arith.h>
#include	"idf.h"
#include	"error.h"
#include	<inp_pkg.body>


int AtEoIF(void)
{
	/*	Make the unstacking of input streams noticable to the
	   	lexical analyzer
	*/
	return 1;
}

/* {$I name} (LLlex.c): how deeply includes nest. The input package
 * saves file_info (INP_VAR) with each buffer it stacks and restores it
 * when that buffer ends, so returning from an include needs nothing. */
#define MAXINCL 16
static int nincl;

int PushInclude(char *name)
{
	/* (called after InsertText: the including file's place is saved) */
	if (nincl >= MAXINCL)
		return 0;
	nincl++;
	FileName = name;
	LineNumber = 1;
	return 1;
}

int IncludeRoom(void)
{
	return nincl < MAXINCL;
}

int
AtEoIT(void)
{
	/* the end of an included file (unit interfaces are inserted
	 * texts too, but none is pushed while an include is open) */
	if (nincl > 0)
		nincl--;
	return 0;
}
