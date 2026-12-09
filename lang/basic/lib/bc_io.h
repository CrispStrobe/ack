#include <stdio.h>
#ifdef __ACK
#include <ack/plat.h>
#endif

/* User file channels 1 .. MAXCHAN (<ack/plat.h> may set fewer: each costs
 * a Filedesc of RAM; OPEN on a higher channel is error 27). */
#ifndef ACKCONF_BASIC_CHANNELS
#define ACKCONF_BASIC_CHANNELS 15
#endif
#define MAXCHAN ACKCONF_BASIC_CHANNELS

/* BASIC file io definitions */

extern FILE *_chanrd;
extern FILE *_chanwr;
extern int   _chann;
/* BASIC file descriptor table */
/* Channel assignment:
   -1		terminal IO
    0		data file
    1-MAXCHAN	user files
*/

/* FILE MODES:*/
#define 	IMODE	1
#define		OMODE	2
#define		RMODE	3

typedef struct {
	char	*fname;
	FILE	*fd;
	int	pos;
	int	mode;	
	int	reclength;
	}Filedesc;
extern Filedesc	 _fdtable[MAXCHAN + 1];
