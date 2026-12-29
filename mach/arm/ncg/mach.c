/*
 * Machine dependent back end routines for the ARM (32-bit ARM mode).
 *
 * Derived from the 1990 Acorn Risc Machine backend (Albert Koelmans et al.);
 * rewritten in the style of the other ncgg back ends for 32-bit ARM Linux.
 */

#include <stb.h>

#define MAXREGVARS	6		/* max number of register variables */
#define MAXREGNAMES	(6 * MAXREGVARS)

struct reg_stuff
{
    char *name;
    long offset;
};

static struct reg_stuff reg[MAXREGVARS];	/* array of reg var details */
static char regnames[MAXREGNAMES];		/* comma-delimited register list */
static int  n_regs;				/* current number of reg vars */
static full n_locals;				/* bytes of local variables */

char *segname[] = {
	".sect .text",
	".sect .data",
	".sect .rom",
	".sect .bss"
};

void
con_part(int sz, word w)
{
	while (part_size % sz)
		part_size++;

	if (part_size == TEM_WSIZE)
		part_flush();
	if (sz == 1 || sz == 2) {
		w &= (sz == 1 ? 0xFF : 0xFFFF);
		part_word = pack_word32(part_word, w, 8 * part_size);
	} else {
		assert(sz == 4);
		part_word = w;
	}
	part_size += sz;
}

void
con_mult(word sz)
{
	if (sz != 8)
		fatal("bad icon/ucon size");
	fprintf(codefile, ".data8\t%s\n", str);
}

int
regscore(long offset, int size, int type, int score, int totype)
{
	if (size > 4)			/* only consider register-sized */
		return -1;		/* variables */

	if (score < 2)
		return -1;

	/* give greater preference to locals */
	if (offset >= 0)
		score *= 4;
	else
		score *= 8;

	return score;
}

void
i_regsave(void)
{
	n_regs = 0;
	*regnames = '\0';
}

void
regsave(const char *name, long offset, int size)
{
	int len;

	if (n_regs >= MAXREGVARS)
		return;

	if (n_regs > 0) {		/* if it is not the first item */
		len = strlen(regnames);
		regnames[len++] = ',';	/* prefix it with a comma */
		regnames[len] = '\0';
	}
	strncat(regnames, name, MAXREGNAMES - strlen(regnames) - 1);

	reg[n_regs].name = (char *) name;	/* add to array of reg vars */
	reg[n_regs++].offset = offset;
}

void
f_regsave(void)
{
	int i;
	long n;
	char *q;

	if (n_regs > 0)
		fprintf(codefile, "STMFD R12<,{%s}\n", regnames);

	for (i = 0; i < n_regs; i++) {	/* load their new values */
		n = reg[i].offset;
		q = reg[i].name;
		if (n > 0)		/* only procedure parameters */
			fprintf(codefile, "LDR %s,[R13,#%ld]\n", q, n);
	}
}

void
regreturn(void)
{
	/* Without local variables the registers are next to R13 and R14. */
	if (n_regs > 0 && n_locals == 0) {
		fprintf(codefile, "LDMFD R12<,{%s,R13,R15}\n", regnames);
		return;
	}
	if (n_regs > 0)
		fprintf(codefile, "LDMFD R12<,{%s}\n", regnames);
	fprintf(codefile, "MOV R12,R13\n");
	fprintf(codefile, "LDMFD R12<,{R13,R15}\n");
}

void
mes(word type)
{
	int argt;

	switch ((int) type) {
	case ms_ext:
		for (;;) {
			switch (argt = getarg(
			    ptyp(sp_cend) | ptyp(sp_pnam) | sym_ptyp)) {
			case sp_cend:
				return;
			default:
				strarg(argt);
				fprintf(codefile, ".define %s\n", argstr);
				break;
			}
		}
	default:
		while (getarg(any_ptyp) != sp_cend)
			;
		break;
	}
}

void
prolog(full nlocals)
{
	n_regs = 0;
	n_locals = nlocals;
	fprintf(codefile, "STMFD R12<,{R13,R14}\n");
	fprintf(codefile, "MOV R13,R12\n");
	if (nlocals)
		fprintf(codefile, "SUB R12,R12,#%ld\n", (long) nlocals);
}

#define CODE_GENERATOR
#define IEEEFLOAT
#define FL_MSL_AT_LOW_ADDRESS	0
#define FL_MSW_AT_LOW_ADDRESS	0
#define FL_MSB_AT_LOW_ADDRESS	0
#include <con_float>
