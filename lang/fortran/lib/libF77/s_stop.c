#include "stdio.h"
#include "f2c.h"
extern void f77_message(char *, long);
extern void f77_cleanup(void);

VOID s_stop(s, n)
char *s;
long int n;
{
f77_cleanup();
if(n > 0)
	{
	f77_message("STOP ", 5L);
	f77_message(s, n);
	f77_message(" statement executed\n", 20L);
	}
exit(0);
}
