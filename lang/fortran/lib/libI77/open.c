#include "sys/types.h"
#if !defined(MSDOS) && !defined(F77_NO_STAT)
#include "sys/stat.h"
#endif
#include "f2c.h"
#include "fio.h"
#include "string.h"
#include "fcntl.h"
#include "unistd.h"
#ifndef O_WRONLY
#define O_RDONLY 0
#define O_WRONLY 1
#endif

extern char *malloc();
extern FILE *fdopen();
extern integer f_clos();
#ifdef NON_ANSI_RW_MODES
char *r_mode[2] = {"r", "r"};
char *w_mode[2] = {"w", "w"};
#else
char *r_mode[2] = {"rb", "r"};
char *w_mode[2] = {"wb", "w"};
#endif

integer f_open(a) olist *a;
{	unit *b;
	int n;
	char buf[256];
	cllist x;
#if !defined(MSDOS) && !defined(F77_NO_STAT)
	struct stat stb;
#endif
	if (!init) f_init();
	if (a->ofnm && (a->ofnmlen < 0 || a->ofnmlen >= sizeof(buf)))
		err(a->oerr,107,"open file name");
	if(a->ounit>=MXUNIT || a->ounit<0)
		err(a->oerr,101,"open")
	curunit = b = f77_get_unit(a->ounit);
	if (!b) err(a->oerr,113,"unit storage");
	if(b->ufd) {
		if(a->ofnm==0)
		{
		same:	if (a->oblnk)
				b->ublnk = *a->oblnk == 'z' || *a->oblnk == 'Z';
			return(0);
		}
#if defined(MSDOS) || defined(F77_NO_STAT)
		if (b->ufnm
		 && strlen(b->ufnm) == a->ofnmlen
		 && !strncmp(b->ufnm, a->ofnm, (unsigned)a->ofnmlen))
			goto same;
#else
		g_char(a->ofnm,a->ofnmlen,buf);
		if (inode(buf,&n) == b->uinode && n == b->udev)
			goto same;
#endif
		x.cunit=a->ounit;
		x.csta=0;
		x.cerr=a->oerr;
		if((n=f_clos(&x))!=0) return(n);
		}
	b->url=a->orl;
	b->ublnk = a->oblnk && (*a->oblnk == 'z' || *a->oblnk == 'Z');
	if(a->ofm==0)
	{	if(b->url>0) b->ufmt=0;
		else b->ufmt=1;
	}
	else if(*a->ofm=='f' || *a->ofm == 'F') b->ufmt=1;
	else b->ufmt=0;
#ifdef url_Adjust
	if (b->url && !b->ufmt)
		url_Adjust(b->url);
#endif
	if (a->ofnm) {
		g_char(a->ofnm,a->ofnmlen,buf);
		if (!buf[0])
			err(a->oerr,107,"open")
		}
	else
		sprintf(buf, "fort.%ld", a->ounit);
	b->uscrtch = 0;
	switch(a->osta ? *a->osta : 'u')
	{
	case 'o':
	case 'O':
#if defined(MSDOS) || defined(F77_NO_STAT)
		if(f77_access(buf))
#else
		if(stat(buf,&stb))
#endif
			err(a->oerr,errno,"open")
		break;
	 case 's':
	 case 'S':
		b->uscrtch=1;
		n = f77_temp(buf);
		if (n < 0) err(a->oerr, errno, "scratch file");
		if (close(n) < 0) {
			(void) f77_unlink(buf);
			err(a->oerr, errno, "scratch file close");
		}
		break;
	case 'n':
	case 'N':
		n = f77_new(buf);
		if (n < 0) err(a->oerr, errno, "new file");
		if (close(n) < 0) err(a->oerr, errno, "new file close");
		break;
	case 'r':	/* Fortran 90 replace option */
	case 'R':
		n = creat(buf, 0666);
		if (n < 0) err(a->oerr, errno, "replace file");
		if (close(n) < 0) err(a->oerr, errno, "replace file close");
		break;
	}

	b->ufnm=(char *) malloc((unsigned int)(strlen(buf)+1));
	if(b->ufnm==NULL) err(a->oerr,113,"no space");
	(void) strcpy(b->ufnm,buf);
	b->uend=0;
	b->uwrt = 0;
	if(isdev(buf))
	{	b->ufd = fopen(buf,r_mode[b->ufmt]);
		if(b->ufd==NULL) err(a->oerr,errno,buf)
	}
	else {
		if((b->ufd = fopen(buf, r_mode[b->ufmt])) == NULL) {
			if ((n = open(buf,O_WRONLY)) >= 0) {
				b->uwrt = 2;
				}
			else {
				n = creat(buf, 0666);
				b->uwrt = 1;
				}
			if (n < 0
			|| (b->ufd = fdopen(n, w_mode[b->ufmt])) == NULL)
				err(a->oerr, errno, "open");
			}
	}
	b->useek=canseek(b->ufd);
#if !defined(MSDOS) && !defined(F77_NO_STAT)
	if((b->uinode=inode(buf,&b->udev))==-1)
		err(a->oerr,108,"open")
#endif
	if(a->orl && b->useek) rewind(b->ufd);
	return(0);
}
fk_open(seq,fmt,n) ftnint n;
{	char nbuf[10];
	olist a;
	(void) sprintf(nbuf,"fort.%ld",n);
	a.oerr=1;
	a.ounit=n;
	a.ofnm=nbuf;
	a.ofnmlen=strlen(nbuf);
	a.osta=NULL;
	a.oacc= seq==SEQ?"s":"d";
	a.ofm = fmt==FMT?"f":"u";
	a.orl = seq==DIR?1:0;
	a.oblnk=NULL;
	return(f_open(&a));
}
isdev(s) char *s;
{
    int fd = open(s, O_RDONLY);
    int answer;
    if (fd < 0) return 0;
    answer = isatty(fd);
    close(fd);
    return answer;
}
