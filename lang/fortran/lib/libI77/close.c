#include "f2c.h"
#include "fio.h"
integer f_clos(a) cllist *a;
{	unit *b;
	int rc = 0;
	if (!init) f_init();
	if(a->cunit >= MXUNIT || a->cunit < 0) return(0);
	b = f77_find_unit(a->cunit);
	if (!b) return 0;
	if(b->ufd==NULL)
		goto done;
	if (!a->csta)
		if (b->uscrtch == 1)
			goto delete;
		else
			goto keep;
	switch(*a->csta) {
		default:
	 	keep:
		case 'k':
		case 'K':
			if(b->uwrt == 1)
				(void) t_runc((alist *)a);
			if(b->ufnm) {
				(void) fclose(b->ufd);
				free(b->ufnm);
				}
			break;
		case 'd':
		case 'D':
		delete:
			if(b->ufnm) {
				(void) fclose(b->ufd);
				if (f77_unlink(b->ufnm)) rc = errno;
				free(b->ufnm);
				}
		}
	b->ufd=NULL;
 done:
	b->uend=0;
	b->ufnm=NULL;
	if (rc) err(a->cerr, rc, "delete file");
	return(0);
	}
 void
f_exit()
{	int i;
	unit *b;
	static cllist xx;
	if (!xx.cerr) {
		xx.cerr=1;
		xx.csta=NULL;
		for(i=0;i<MXUNIT;i++)
		{
			b = f77_find_unit(i);
			if (!b) continue;
			if (b->ufd && b->uwrt)
				(void) fflush(b->ufd);
			xx.cunit=i;
			(void) f_clos(&xx);
		}
	}
}
flush_()
{	int i;
	unit *b;
	for(i=0;i<MXUNIT;i++)
	{	b = f77_find_unit(i);
		if(b && b->ufd != NULL) (void) fflush(b->ufd);
	}
}
