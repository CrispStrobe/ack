/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* $Id$ */

#include "tables.h"
#include "types.h"

#define ex_ap(y)        fprintf(codefile,".extern %s\n",y)
#define in_ap(y)        /* nothing */

#define newilb(x)       fprintf(codefile,"%s:\n",x)
#define newdlb(x)       fprintf(codefile,"%s:\n",x)
#define dlbdlb(x,y)     fprintf(codefile,"%s = %s\n",x,y)
#define newlbss(l,x)    fprintf(codefile,".comm %s,%u\n",l,x);

#define cst_fmt         "%d"
#define off_fmt         "%d"
#define ilb_fmt         "I%x_%x"
#define dlb_fmt         "_%d"
#define hol_fmt         "hol%d"

#define hol_off         "%ld+hol%d"

#define con_cst(x)      fprintf(codefile,".data2\t%ld\n",x)
#define con_ilb(x)      fprintf(codefile,".data2\t%s\n",x)
#define con_dlb(x)      fprintf(codefile,".data2\t%s\n",x)

#define modhead \
	"BASE\t= 240\n" \
	"F_DUM\t= 0\n" \
	"\t.extern ADDR, ARTH, Asp, BRANCH, Blm, Cff, Cfi\n" \
	"\t.extern Cfu, Cif, Cii, Cmf4, Cmf8, Cmi, Cmi4\n" \
	"\t.extern Cms, Cmu, Cmu2, Cmu4, Com, Csa, Csb\n" \
	"\t.extern Cuf, Div, Dup, Duv, Dvf4, Dvf8, Dvi2\n" \
	"\t.extern Dvi4, Dvu2, Dvu4, ERRPROC, Exg, Exg2, Fef4\n" \
	"\t.extern Fef8, Fif4, Fif8, Gto, HP, IGNMASK, Indir\n" \
	"\t.extern Inn, Ior, LB, LBl, Lar, Lcs, Ldi\n" \
	"\t.extern Ldo, Lfr8, Locaddr, Loi, Loi1, Loil, Lol\n" \
	"\t.extern Los, Lxa1, Lxa2, Lxl, Mlf4, Mlf8, Mli2\n" \
	"\t.extern Mli4, Mlinp, Mlu2, Mlu4, Mon, Mul, NBYTES\n" \
	"\t.extern Ngf4, Ngf8, Ngi2, Ngi4, Pop, Printstack, Pro\n" \
	"\t.extern Push, RETURN, Ret, Ret8, Rmi2, Rmi4, Rmu2\n" \
	"\t.extern Rmu4, Rol4, Rolw, Ror4, Rorw, Rtt, SP\n" \
	"\t.extern Sar, Sbf4, Sbf8, Sbi2, Sbi4, Sdi, Sdo\n" \
	"\t.extern Set, Sli2, Sli4, Sri2, Sri4, Sru2, Sru4\n" \
	"\t.extern Sti, Sti1, Stii, Stil, Stl, Sts, Teq\n" \
	"\t.extern Test2, TestFFh, Tge, Tgt, Tle, Tlt, Tne\n" \
	"\t.extern Trap, UNSIGN, Xor, Zer, Zrf4, Zrf8, Zrl\n" \
	"\t.extern Aar, Adf4, Adf8, Adi2, Adi4, hol0\n" \
	".sect .zero; .sect .text; .sect .rom; .sect .data; .sect .bss\n"

#define fmt_id(ft, fs)	sprintf(fs,"_%s",ft)

#define BSS_INIT        0

void con_float(void);
void con_mult(word sz);
void con_part(int sz, word w);
void mes(word type);
void prolog(full nlocals);


