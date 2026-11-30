#include "f2c.h"
#include "fio.h"
integer f_rew(a) alist *a;
{
	unit *b;
	if (!init) f_init();
	if(a->aunit>=MXUNIT || a->aunit<0)
		err(a->aerr,101,"rewind");
	b = f77_find_unit(a->aunit);
	if(b == NULL || b->ufd == NULL || b->uwrt == 3)
		return(0);
	if(!b->useek)
		err(a->aerr,106,"rewind")
	if(b->uwrt) {
		(void) t_runc(a);
		b->uwrt = 3;
		}
	rewind(b->ufd);
	b->uend=0;
	return(0);
}
