/* STARTUP PROCEDURE FOR UNIX FORTRAN PROGRAMS */

#include "stdio.h"
#include "signal.h"
#include "stdlib.h"

#ifndef SIGIOT
#define SIGIOT SIGABRT
#endif

extern void f77_cleanup(void);

extern void sig_die();

#ifndef F77_NO_SIGNALS
static void sigfdie(n)
{
sig_die("Floating Exception", 1);
}


static void sigidie(n)
{
sig_die("IOT Trap", 1);
}

#ifdef SIGQUIT
static void sigqdie(n)
{
sig_die("Quit signal", 1);
}
#endif


static void sigindie(n)
{
sig_die("Interrupt", 0);
}



static void sigtdie(n)
{
sig_die("Killed", 0);
}
#endif


int xargc;
char **xargv;

main(argc, argv)
int argc;
char **argv;
{
xargc = argc;
xargv = argv;
#ifndef F77_NO_SIGNALS
#ifdef SIGFPE
signal(SIGFPE, sigfdie);	/* ignore underflow, enable overflow */
#endif
signal(SIGIOT, sigidie);
#ifdef SIGQUIT
if(signal(SIGQUIT,sigqdie) == SIG_IGN)
	signal(SIGQUIT, SIG_IGN);
#endif
if(signal(SIGINT, sigindie) == SIG_IGN)
	signal(SIGINT, SIG_IGN);
#ifdef SIGTERM
signal(SIGTERM,sigtdie);
#endif
#endif

#ifdef pdp11
	ldfps(01200); /* detect overflow as an exception */
#endif

MAIN__();
f77_cleanup();
exit(0);	/* exit(0) rather than return(0) to bypass Cray bug */
}
