/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#ifndef __OVL_H_INCLUDED__
#define __OVL_H_INCLUDED__

/* Static frames for mach/i51/be (ovl.c). */
extern long ovl_xsize, ovl_isize, ovl_ibase, ovl_pos;
void ovl_pass0(char** argv);
void ovl_rewrite(char* file);
long ovl_bss(int sect);

#endif /* __OVL_H_INCLUDED__ */
