/* $Id$ */
/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#ifndef nil
#define nil 0
#endif

#define word_constant(c)	(-32768L<=(c) && (c)<=32767L)
void Label(int L);
void dot_label(int L);
void branch(int *L);
int new_label(int *L);
int new_dot_label(int *L);
char * proc_label(int L, char *name);
extern char *curr_file;

/* dtrg: hack to avoid clashing with the Posix exp() function. */
#define exp myexp

void cwv(void);
void cvw(void);
void bxx(int pos, int op, int L);
void cvbyte(void);
void Loc(long cst);
void Lol(int offset);
void Lolp(int offset);
void Lil(int offset);
void Lof(int offset);
void Lofp(int offset);
void Lif(int offset);
void Txx(int op);
void xxi(int op);
void Stl(int offset);
void Inl(int offset);
void Del(int offset);
void Loe(char *name, int offset);
void cmi(void);
void ngi(void);
void and(void);
void ior(void);
void xor(void);
void sli(void);
void sri(void);
void com(void);
void lar(void);
void lxl(int offset);
void lxa(int offset);
void lfr(int size);
void ste(char *lab, int offset);
void lae(char *lab, int offset);
void aar(void);
void rck(void);
void lal(int offset);
void adp(int offset);
void ldc0(void);
void zeq(int lab);
void zne(int lab);
void zlt(int lab);
void zgt(int lab);
void blm(int size);
void sti(int size);
void cal(char *lab);
void asp(int size);
void loc(int cst);
void lor0(void);
void loi(int size);
void pro(char *lab);
void ret(int size);
void x_end(int size);
void stl(int offset);
void laedot(int lab);
void del(int offset);
void lol(int offset);
void ldl(int offset);
void meswp(void);
void meserr(void);
void init_rt(void);
void exp(char *lab);
void rom(int size, long c);
void blt(int lab);
void magic(void);
void lin(void);
void tst(void);
void fil(void);
void trp(void);
void main_fil(void);
void init(void);
void openfile(char *file);
void closefile(void);
void maxdes(void);

void par_begin(void);
void par_fork(int *NONZERO);
void par_end(void);
void resumenext(void);
void no_deadlock(void);
extern int Lflag;
extern char *file_prefix;
