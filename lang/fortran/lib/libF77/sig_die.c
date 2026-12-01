#include "stdio.h"
#include "signal.h"
#include "string.h"
extern void f77_message(char *, long);

#ifndef SIGIOT
#define SIGIOT SIGABRT
#endif

 void
sig_die(s, kill)
char *s;
int kill;
{
	/* Finish existing Fortran output before writing the fixed diagnostic. */
	extern void exit(), f77_cleanup();
	f77_cleanup();
	f77_message(s, (long)strlen(s));
	f77_message("\n", 1L);

	if(kill)
		{
		/* now get a core */
		signal(SIGIOT, SIG_DFL);
		abort();
		}
	else
		exit(1);
	}
