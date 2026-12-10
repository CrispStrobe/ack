/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#define	WRBIT	0100000
#define	TXTBIT	040000
#define	EOFBIT	020000
#define	ELNBIT	010000
#define	WINDOW	04000
#define	MAGIC	0252

#ifdef __ACK
#include <ack/plat.h>	/* a platform may set PC_BUFLEN */
#endif
/* ACKCONF_PC_EXIT_FLUSH 1: at the end of the program _hlt only completes and
 * flushes the files that were written to (through a pointer that _outcpt
 * sets), and closes none: an empty program then links no file closing,
 * buffer flushing or close(). For targets without a file system (i51).
 * ACKCONF_PC_SMALL_INI 1: _ini leaves INPUT and OUTPUT to _inistd, which
 * the compiler calls only when the program heading names one of them (a
 * caller of _ini other than the Pascal compiler must call it too). */
#ifndef ACKCONF_PC_EXIT_FLUSH
#define ACKCONF_PC_EXIT_FLUSH 0
#endif
#ifndef ACKCONF_PC_SMALL_INI
#define ACKCONF_PC_SMALL_INI 0
#endif
#ifndef PC_BUFLEN
#define	PC_BUFLEN	1024	/* a platform may set its own; see -B in the compiler */
#endif

struct file {
	char	*ptr;
	unsigned flags;
	char	*fname;
	int	ufd;
	int	size;
	int	count;
	int	buflen;
	char	bufadr[PC_BUFLEN];
};
