/* $Id: mach5.c, v3.3 25-Apr-89 AJM */
/*
 * ARM machine dependent assembler helpers.
 *
 * Reworked for 32-bit ARM (ARMv4 and later) with a separate linker:
 * relocatable output (RELOCATION, not ASLD), symbolic addresses are
 * loaded from a literal pool so that only 32-bit absolute
 * and ARM branch relocations are needed.
 */

/* addtype's storage comes from comm3.c; see mach0.c and mach1.c. */

/* Choose a scratch register that clobbers neither the destination (rd) nor
   the source (rs) of an instruction.  R11 is the backend's own scratch
   register, so prefer it. */
static int scratchreg(int rd, int rs)
{
	static const int candidates[] = { 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0 };
	int i;

	for (i = 0; i < (int) (sizeof(candidates) / sizeof(candidates[0])); i++)
		if (candidates[i] != rd && candidates[i] != rs)
			return candidates[i];
	return 11;
}

/*
 * Literal pools.
 *
 * An address or a large constant is a word near the code:
 *
 *	LDR <reg>,[PC,#distance]
 *
 * The words of several instructions are collected and put behind a return or
 * a branch, where the processor does not come. Instructions that need the
 * same word share it. The distance is at most 4095, so when no such place
 * comes in time, a branch around the words is made.
 *
 * Pass 1 decides where the pools go and which words are shared. In later
 * passes the code can only shrink, so what is within reach stays so. The
 * later passes repeat the decisions, which are numbered in order. Pass 2
 * finds the address of each word and pass 3 uses it.
 */

#define POOLNEAR	2048	/* old enough to use a free place */
#define POOLFAR		3800	/* make a place now */

struct word {
	const item_t *w_item;	/* the only symbol in the expression, or 0 */
	valu_t w_offset;	/* added to that symbol */
	short w_typ;		/* the word itself, for this pass */
	valu_t w_val;
	valu_t w_relonami;
	long w_number;
};

static struct pool {
	struct word *p_words;
	int p_nwords;
	int p_max;
	ADDR_T p_first;		/* address of the first instruction using it */
} pools[SECTMAX];

/* A growing table of decisions or addresses. */
struct longs {
	long *l_tab;
	long l_max;
};

static struct longs useword;	/* word used by each LDR */
static struct longs wordaddr;	/* address of each word */
static struct longs choices;	/* other decisions of pass 1 */
static long nuses, nwords, nchoices;
static short poolpass = -1;

static const item_t *symbol;	/* last symbol in the expressions */
static int nsymbols;		/* and how many there were */
static ADDR_T symboldot;	/* where that was */
static const sect_t *symbolsect;
static long lastins, previns;	/* the last two instructions */

static long *entry(struct longs *l, long i)
{
	if (i >= l->l_max) {
		l->l_max = 2 * i + 256;
		l->l_tab = realloc(l->l_tab, l->l_max * sizeof(long));
		if (l->l_tab == 0)
			fatal("out of memory");
	}
	return &l->l_tab[i];
}

static void poolstart(void)
{
	if (poolpass != pass) {
		poolpass = pass;
		nuses = nwords = nchoices = 0;
		lastins = previns = 0;
	}
}

/* Let pass 1 choose, and repeat the choice in the other passes. */
static int choice(int now)
{
	long *p;

	poolstart();
	p = entry(&choices, nchoices++);
	if (pass == PASS_1)
		*p = now;
	return (int) *p;
}

/* Forget the symbols of a data directive before this instruction. */
static void oldsymbols(void)
{
	if (DOTSCT != symbolsect || (DOTSCT != NULL && (ADDR_T) DOTVAL != symboldot)) {
		symbol = 0;
		nsymbols = 0;
	}
}

void poolsymbol(const item_t *ip)
{
	oldsymbols();
	symbolsect = DOTSCT;
	if (DOTSCT != NULL)
		symboldot = DOTVAL;
	symbol = ip;
	nsymbols++;
}

void poollabel(void)
{
	symbol = 0;
	nsymbols = 0;
}

void emitins(long ins)
{
	poolstart();
	previns = lastins;
	lastins = ins & 0xFFFFFFFFL;
	emit4(ins);
}

/* LDR reg,=val */
static void litload(long cond, int reg, short typ, valu_t val)
{
	struct pool *pp;
	struct word *wp = 0;
	const item_t *item = 0;
	valu_t offset = val;
	long number, distance;
	int i;

	poolstart();
	oldsymbols();
	if (DOTSCT == NULL)
		nosect();
	pp = &pools[DOTTYP - S_MIN];
	if (pass == PASS_1) {
		int same = nsymbols == 0 && typ == S_ABS;

		if (nsymbols == 1 && !(typ & S_DOT) && !(symbol->i_type & S_VAR)) {
			item = symbol;
			if ((item->i_type & S_TYP) != S_UND && !(item->i_type & S_COM))
				offset = val - item->i_valu;
			same = 1;
		}
		for (i = 0; same && i < pp->p_nwords; i++) {
			struct word *q = &pp->p_words[i];

			if (q->w_item == item && q->w_offset == offset
			    && (item != 0 || q->w_typ == S_ABS)) {
				wp = q;
				break;
			}
		}
		number = wp ? wp->w_number : nwords;
		if (!same)
			typ = S_UND;	/* never found again */
		*entry(&useword, nuses) = number;
	} else
		number = *entry(&useword, nuses);
	nuses++;

	if (number == nwords) {
		nwords++;
		if (pp->p_nwords == pp->p_max) {
			pp->p_max = 2 * pp->p_max + 32;
			pp->p_words = realloc(pp->p_words,
			    pp->p_max * sizeof(struct word));
			if (pp->p_words == 0)
				fatal("out of memory");
		}
		if (pp->p_nwords == 0)
			pp->p_first = DOTVAL;
		wp = &pp->p_words[pp->p_nwords++];
		wp->w_item = item;
		wp->w_offset = offset;
		wp->w_typ = typ;
		wp->w_val = val;
		wp->w_relonami = relonami;
		wp->w_number = number;
	}
	relonami = 0;

	distance = 0;
	if (pass == PASS_3) {
		distance = *entry(&wordaddr, number) - (long) DOTVAL - 8;
		if (distance < -4095 || distance > 4095)
			serror("constant too far from its instruction");
	}
	if (distance < 0)
		emitins(cond | 0x051F0000L | ((long) reg << 12) | -distance);
	else
		emitins(cond | 0x059F0000L | ((long) reg << 12) | distance);
}

/* Put the words of the current section here. */
static void poolwords(void)
{
	struct pool *pp = &pools[DOTTYP - S_MIN];
	int i;

	for (i = 0; i < pp->p_nwords; i++) {
		struct word *wp = &pp->p_words[i];

		*entry(&wordaddr, wp->w_number) = (long) DOTVAL;
#ifdef RELOCATION
		relonami = wp->w_relonami;
		newrelo((int) wp->w_typ, RELO4);
		relonami = 0;
#endif
		emit4((long) wp->w_val);
	}
	pp->p_nwords = 0;
}

/* See if a data instruction uses the program counter. Code such as
 *	MOV R14,R15
 *	MOV R15,R11
 * counts the instructions that follow. */
static int usespc(long ins)
{
	switch ((ins >> 25) & 7) {
	case 0:
		if ((ins & 0xF) == 15)
			return 1;
		/* FALLTHROUGH */
	case 1:
	case 2:
		/* also as destination; the LDR of a literal is no problem */
		return ((ins >> 12) & 0xF) == 15
		    || (((ins >> 16) & 0xF) == 15 && (ins & 0x0F7F0000L) != 0x051F0000L);
	case 3:
		return (ins & 0xF) == 15 || ((ins >> 12) & 0xF) == 15
		    || ((ins >> 16) & 0xF) == 15;
	case 4:
		return (ins & 0x8000) != 0;
	default:
		return 0;
	}
}

/* After each instruction: is this the place for a pool? */
void insend(void)
{
	struct pool *pp;
	long age;
	int leaves, place;

	symbol = 0;
	nsymbols = 0;
	if (DOTSCT == NULL)
		return;
	poolstart();
	pp = &pools[DOTTYP - S_MIN];
	if (pp->p_nwords == 0)
		return;
	age = (long) (DOTVAL - pp->p_first) + 4 * pp->p_nwords;
	leaves = (lastins & 0xFE108000L) == 0xE8108000L	/* LDM {..,R15} */
	    || lastins == 0xE1A0F00EL			/* MOV R15,R14 */
	    || (lastins & 0xFF000000L) == 0xEA000000L;	/* BAL */
	place = 0;
	if (!usespc(previns)) {
		if (leaves && age > POOLNEAR)
			place = 1;
		else if (!usespc(lastins) && age > POOLFAR)
			place = 2;
	}
	place = choice(place);
	if (place == 2)
		emit4(0xEA000000L | ((pp->p_nwords - 1) & 0xFFFFFF));
	if (place)
		poolwords();
}

/* At the end of the source, for all sections. */
void poolfinish(void)
{
	int i;

	poolstart();
	for (i = 0; i < SECTMAX; i++) {
		if (pools[i].p_nwords == 0)
			continue;
		switchsect(i + S_MIN);
		align((valu_t) 4);
		poolwords();
	}
}

void branch(word_t brtyp, word_t link, valu_t val, short typ)
{
	uvalu_t offset;

	/*
	 * A branch to a symbol in another section, or not yet defined, needs a
	 * relocation.  The value stored in the instruction is still the
	 * displacement from the instruction to the symbol as far as this
	 * object can tell: the linker adds the difference between the
	 * referencing and the referenced section (and the pipeline offset of
	 * 8 bytes is included here, before the division by four).
	 */
	/* A signed 24-bit word displacement covers [-2^25, 2^25) bytes.
	 * Bias in unsigned arithmetic so extreme expressions cannot overflow. */
	offset = (uvalu_t)val - (uvalu_t)DOTVAL - 8;
	if (pass == PASS_3 && ((offset & 3) || offset + 0x02000000 >= 0x04000000))
		serror("ARM branch offset out of range or unaligned");
	offset = (offset >> 2) & 0xFFFFFF;

	if (typ == S_UND || (typ & S_TYP) != DOTTYP) {
#ifdef RELOCATION
		newrelo((int) typ, RELOARM | RELPC);
#endif
	}

	emitins((long) brtyp | (long) link | offset);
	return;
}

void data(long opc, long ins, valu_t val, short typ)
{
	valu_t tmpval;
	int adrflag = 0;

	if (typ == S_REG) {	/* The argument is a register */
		emitins(opc | ins | (long) val);
		return;
	}

/* An address or constant that is not known yet (or lives in another
   section) is loaded from the literal pool.  ARMv4 has no single
   instruction that can hold an arbitrary 32-bit immediate, and the
   linker can only patch whole words. */

	if (choice((typ & S_TYP) != S_ABS)) {
		word_t cond = (word_t) (ins & 0xF0000000L);
		int rd = (int) ((ins >> 12) & 0xF);
		int rs = (int) ((ins >> 16) & 0xF);

		if (opc == 0xff || opc == MOV) {
			litload((long) cond, rd, typ, val);
			return;
		}
		if (opc == MVN) {
			litload((long) cond, rd, typ, val);
			emitins((long) cond | 0x01E00000L | ((long) rd << 12) |
			    (long) rd);
			return;
		}
		rs = scratchreg(rd, rs);
		litload((long) cond, rs, typ, val);
		emitins(opc | ins | (long) rs);
		return;
	}

/*
 * ncgg can hand over a 32-bit value sign-extended to 64 bits (it evaluates
 * masks such as "0xCE000000" in signed 32-bit arithmetic and passes the
 * result on as a negative number).  The ARM works on 32-bit values, so the
 * encoder below sees the unsigned 32-bit form.
 */
	if (val < 0)
		val = (valu_t) (uint32_t) val;

/* Do a bit of optimisation here, since the backend might produce instructions
   of the type    MOV R0, R0, #0.   We can ignore these. */

	if (((opc == ADD) || (opc == SUB)) && (val == 0)) {	/* ADD or SUB 0 ? */
		if ((ins & 0x000F0000) == ((ins & 0x0000F000) << 4)) /* Same reg ? */
			return;		/* Don't emit anything */
	}

/* No optimisation, so carry on ... */

	ins |= 0x02000000;	/* The argument is an immediate value */
	tmpval = val;
	if (opc == 0xff) {		/* This is an ADR */
		adrflag = 1;
		opc = MOV;
	}

	if ((typ & S_TYP) == S_ABS) {	/* An absolute value */
		if (calcimm(&opc, &tmpval, typ)) {
			emitins(opc | ins | (long) tmpval);
			return;
		}
	}

/* A plain number is the same in all passes. If it takes three instructions
   or more, a word in the literal pool is shorter. */

	oldsymbols();
	if (choice(nsymbols == 0 && typ == S_ABS && !adrflag)) {
		word_t cond = (word_t) (ins & 0xF0000000L);
		int rd = (int) ((ins >> 12) & 0xF);
		int rs = (int) ((ins >> 16) & 0xF);

		if (opc == MOV && !(ins & 0x00100000L)) {
			if (val & 0xFFFF0000) {
				litload((long) cond, rd, typ, val);
				return;
			}
			putaddr(opc, ins, (long) val, 2);
			return;
		} else if (opc != MOV && opc != MVN && opc != ADD && opc != SUB) {
			rs = scratchreg(rd, rs);
			litload((long) cond, rs, typ, val);
			emitins(opc | (ins & ~0x02000000L) | (long) rs);
			return;
		}
	}

	tmpval = val;
	if (!adrflag) {		/* Don't do this for ADRs */
		if (oursmall(calcimm(&opc, &tmpval, typ), 12)) {
			emitins(opc | ins | (long) tmpval);
			return;
		}
	}

	if (opc == MOV || opc == MVN || opc == ADD || opc == SUB) {
		if (!bflag && pass == PASS_3) {	/* Debugging info */
			/* warning("MOV/ADD extension"); */
			/* if (dflag)
				printf("value: %lx\n", (long) val);*/
		}
		if (oursmall((val & 0xFFFF0000) == 0, 8)) {
			putaddr(opc, ins, (long) val, 2);
			return;
		}
		if (oursmall((val & 0xFF000000) == 0, 4)) {
			putaddr(opc, ins, (long) val, 3);
			return;
		}
		putaddr(opc, ins, (long) val, 4);
		return;
	}

/*
 * The immediate does not fit the 12-bit encoding and the instruction is not
 * one that can be built up in place.  Load the value into a scratch register
 * with a fixed four-instruction MOV/ADD sequence (so that all three passes
 * agree on the size) and use the register form of the operation.
 */

	{
		word_t cond = (word_t) (ins & 0xF0000000L);
		int rd = (int) ((ins >> 12) & 0xF);
		int rs = (int) ((ins >> 16) & 0xF);
		int scratch = scratchreg(rd, rs);

		putaddr(MOV, (long) cond | 0x02000000L | ((long) scratch << 12),
		    (long) val, 4);
		emitins(opc | (ins & ~0x02000000L) | (long) scratch);
	}
	return;
}


/* Calculate an immediate value.  This is not as easy as it sounds, because
   the ARM uses an 8-bit value and 4-bit shift to encode the value into a
  12-bit field.  Unfortunately this means that some numbers may not fit at
   all. */

int calcimm(word_t *opc, valu_t *val, short typ)
{
	int i = 0;

	if (typ == S_UND)
		return (0);	/* Can't do anything with an undefined label */

	if ((*val & 0xFFFFFF00) == 0)	/* Value is positive, but < 256, */
		return (1);		/* so doesn't need a shift */

	if ((~*val & 0xFFFFFF00) == 0) {	/* Value is negative, but < 256, */
		if (*opc == AND) {	/* so no shift required, only */
			*val = ~*val;	/* inversion */
			*opc = BIC;
			return (1);
		}
		if (*opc == MOV) {
			*val = ~*val;
			*opc = MVN;
			return (1);
		}
		if (*opc == ADC) {
			*val = ~*val;
			*opc = SBC;
			return (1);
		}
	}
	if ((-1 * *val & 0xFFFFFF00) == 0) {	/* Same idea ... */
		if (*opc == ADD) {
			*val *= -1;
			*opc = SUB;
			return (1);
		}
		if (*opc == CMP) {
			*val *= -1;
			*opc = CMN;
			return (1);
		}
	}

	do {				/* Now we need to shift */
		rotateleft2(&*val);	/* Rotate left by two bits */
		i++;
		if ((*val & 0xFFFFFF00) == 0) {	/* Got a value < 256 */
			*val = *val | i << 8;	/* OR in the shift */
			return (1);
		}
		if ((~*val & 0xFFFFFF00) == 0) {	/* If negative, carry out */
			if (*opc == AND) {	/* inversion as before */
				*val = ~*val | i << 8;
				*opc = BIC;
				return (1);
			}
			if (*opc == MOV) {
				*val = ~*val | i << 8;
				*opc = MVN;
				return (1);
			}
			if (*opc == ADC) {
				*val = ~*val | i << 8;
				*opc = SBC;
				return (1);
			}
		}
	} while (i < 15);

	return (0);	/* Failed if can't encode it after 16 rotates */
}


/* Calculate an offset in an address */

word_t calcoffset(valu_t val)
{
	if ((val & 0xFFFFF000) == 0)
		return (val | 0x00800000);
	val *= -1;
	if ((val & 0xFFFFF000) == 0)
		return (val);
	serror("offset out of range");
	return (0);
}


/* This routine deals with STR and LDR instructions */

void strldr(long opc, long ins, valu_t val, short typ)
{

	long reg, reg2;		/* The registers we are using */
	long tmpval;

/* An address that is not known yet (or lives in another section): load the
   address itself from the literal pool, then use it as the base
   register. */

	if (typ != S_REG && choice((typ & S_TYP) != S_ABS)) {
		word_t cond = (word_t) (ins & 0xF0000000L);

		reg = (ins & 0x0000F000L) >> 12;	/* register field */
		if (opc == LDR) {
			litload((long) cond, (int) reg, typ, val);
			emitins(opc | ins | (long) 0x01000000L | (reg << 16));
			return;
		}

/* STR: we must not overwrite the register holding the value, so use a
   scratch register as the base. */

		reg2 = scratchreg((int) reg, (int) reg);
		litload((long) cond, (int) reg2, typ, val);
		emitins(opc | ins | (long) 0x01000000L | (reg2 << 16));
		return;
	}

/* If the expression was a register, then just output it and save 24
   bytes */

	if (success) {
		emitins(opc | ins | (long) val);
		return;
	}

	reg = ins & 0x0000F000;		/* Extract register from instruction */

	if (opc == LDR) {

		tmpval = val - DOTVAL - 8;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 16)) {	/* If it's +ve */
			emitins(opc | ins | tmpval | 0x018F0000);	/* PC rel, up bit */
			return;
		}

		tmpval *= -1;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 16)) {	/* If it's -ve */
			emitins(opc | ins | tmpval | 0x010F0000);	/* PC rel, no up bit */
			return;
		}

		if (!bflag && pass == PASS_3) {	/* Debugging info */
			/* warning("LDR address extension"); */
			if (dflag)
				printf("value: %lx\n", (long) val);
		}

		opc = 0x03A00000;	/* Set opc for putaddr */

		if (oursmall((val & 0xFFFF0000) == 0, 8)) {
			putaddr(opc, ins & 0xFFBFFFFF, (long) val, 2);
			emitins(0x05100000 | ins | reg << 4);
			return;
		}
		if (oursmall((val & 0xFF000000) == 0, 4)) {
			putaddr(opc, ins & 0xFFBFFFFF, (long) val, 3);
			emitins(0x05100000 | ins | reg << 4);
			return;
		}
		putaddr(opc, ins & 0xFFBFFFFF, (long) val, 4);
		emitins(0x05100000 | ins | reg << 4);
		return;
	}

/* If the failure was an STR instruction, things are a bit more complicated as
   we can't overwrite the register before we store its value.  We therefore
   need to use another register as well, which must be saved and restored.
   This register is saved on a stack pointed to by R12.  Apart from this
   complication, the scheme is similar to the LDR above.  */

	if (opc == STR) {
		reg2 = reg >> 12;	    /* Use R6 as the second register, */
		reg2 = (reg2 == 6 ? 0 : 6); /* or R0 if we can't */

		tmpval = val - DOTVAL - 8;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 24)) {	/* If it's +ve */
			emitins(opc | ins | tmpval | 0x018F0000);	/* PC rel, up bit */
			return;
		}

		tmpval *= -1;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 24)) {	/* If it's -ve */
			emitins(opc | ins | tmpval | 0x010F0000);	/* PC rel, no up bit */
			return;
		}

		if (!bflag && pass == PASS_3) {	/* Debugging info */
			/* warning("STR address extension"); */
			if (dflag)
				printf("value: %lx\n", (long) val);
		}

		opc = 0x03A00000;	/* Set opc for putaddr */

		if (oursmall((val & 0xFFFF0000) == 0, 8)) {
			emitins(0xE92C0000 | 1 << reg2);
			putaddr(opc, (ins & 0xFFBF0FFF) | reg2 << 12, (long) val, 2);
			emitins(0x05000000 | ins | reg2 << 16);
			emitins(0xE8BC0000 | 1 << reg2);
			return;
		}
		if (oursmall((val & 0xFF000000) == 0, 4)) {
			emitins(0xE92C0000 | 1 << reg2);
			putaddr(opc, (ins & 0xFFBF0FFF) | reg2 << 12, (long) val, 3);
			emitins(0x05000000 | ins | reg2 << 16);
			emitins(0xE8BC0000 | 1 << reg2);
			return;
		}
		emitins(0xE92C0000 | 1 << reg2);
		putaddr(opc, (ins & 0xFFBF0FFF) | reg2 << 12, (long) val, 4);
		emitins(0x05000000 | ins | reg2 << 16);
		emitins(0xE8BC0000 | 1 << reg2);
		return;
	}

}


/* LDRH, LDRSB, LDRSH and STRH. The address comes in the form that LDR and STR
   use; these instructions have other fields for it. */
void halfword(long opc, long cond, long reg, valu_t val, short typ)
{
	long address = (long) val;

	if (!success) {		/* a label, not a register */
		long base = (opc & 0x00100000L) ? reg : scratchreg((int) reg, (int) reg);

		litload(cond, (int) base, typ, val);
		address = 0x01000000L | (base << 16);
	}
	if (address & 0x02000000L) {	/* a register as offset */
		if (address & 0xFF0)
			serror("no shift possible here");
		opc |= address & 0xF;
	} else {
		if (address & 0xF00)
			serror("offset out of range");
		opc |= 0x00400000L | (address & 0xF0) << 4 | (address & 0xF);
	}
	emitins(opc | cond | (address & 0x01AF0000L) | reg << 12);
}

/* This routine deals with ADR instructions.  The ARM does not have a
   'calculate effective address' instruction, so we use ADD, SUB, MOV or
   MVN instead.  ADR is not a genuine instruction, but is provided to make
   life easier.  At present these are all calculated by using a MOV and
   successive ADDs.  Even if the address will fit into a single MOV, we
   still use two instructions; the second is a no-op.  This is to cure the
   optimisation problem with mobile addresses ! */


void calcadr(word_t ins, word_t reg, valu_t val, short typ)
{
	valu_t tmpval = val;
	word_t opc = 0xff;	/* Dummy opc used as a flag for data() */

/* First check that the address is in range */

	/*
	 * 32-bit ARM can materialise any address, either with an inline
	 * literal (symbols) or a MOV/ADD sequence (absolute values), so there
	 * is no 26-bit range check any more.
	 */
	(void) tmpval;

/* Can't do it PC relative, so use an absolute MOV instead */

	data(opc, ins | reg << 12, val, typ);
	return;
}


word_t calcshft(valu_t val, short typ, word_t styp)
{
	if (typ == S_UND)
		return (0);

	if (val & 0xFFFFFFE0)
		serror("shiftcount out of range");

	if (styp && !val)
		warning("shiftcount 0");

	return ((val & 0x1F) << 7);
}

/* Rotate the low 32 bits left by two.  valu_t is 64 bits wide, so the shift
   has to be truncated: without that the value grows instead of rotating and
   calcimm never finds an 8-bit form (bit 31 set, e.g. #0xCE000000). */
void rotateleft2(valu_t *x)
{
	unsigned long bits;

	bits = (unsigned long) *x & 0xC0000000UL;
	*x = (long) ((uint32_t) (((unsigned long) *x) << 2) | (bits >> 30));
	return;
}


/*
   This routine overcomes the 12-bit encoding problem by outputting a number
   a byte at a time.  For a MOV, it first uses a MOV, then successive ADDs.
   It will not use any more ADDs than needed to completely output the number.
   A similar approach is used for ADDs and SUBs.
   There is a problem here with optimisation in the third pass; if the
   instruction needed two ADDs in the second pass, but only one in the third
   pass, then the second ADD is replaced with a no-op.  We cannot emit one
   less instruction, because that will upset other addresses.
*/

void putaddr(long opc, long ins, long val, int count)
{
	long tmpval = val;
	long reg = ins & 0x0000F000;

	emitins(opc | ins | (val & 0x000000FF));

	/* the other instructions add to the result of the first one */
	ins &= ~0x000F0000L;

	tmpval = (val & 0x0000FF00) >> 8 | 0x00000C00;

/* Decide what to use for the additional instructions */

	if (opc == 0x03a00000)		/* This one is for strldr */
		opc = 0x02800000;

	if (opc == MOV)
		opc = ADD;

	if (opc == MVN)
		opc = SUB;

	if ((tmpval & 0x000000FF) != 0)
		emitins(opc | ins | reg << 4 | tmpval);
	else
		emitins(0xE1A00000);	/* No-op (MOV R0,R0; the NV condition is undefined from ARMv5 on) if a zero argument */

	if (count == 3 || count == 4) {	/* Must use three or more instructions */
		if ((val & 0xFFFF0000) != 0) {
			tmpval = (val & 0x00FF0000) >> 16 | 0x00000800;
			emitins(opc | ins | reg << 4 | tmpval);
		} else
			emitins(0xE1A00000);	/* No-op (MOV R0,R0; the NV condition is undefined from ARMv5 on) */
	}

	if (count == 4) {	/* Must use four instructions */
		if ((val & 0xFF000000) != 0) {
			tmpval = (val & 0xFF000000) >> 24 | 0x00000400;
			emitins(opc | ins | reg << 4 | tmpval);
		} else
			emitins(0xE1A00000);	/* No-op (MOV R0,R0; the NV condition is undefined from ARMv5 on) */
	}

	return;
}


/* The following piece of code is stolen from comm7.c; it needs some minor
   fixes for the ARM, so it is included here rather than altering the existing
   code.  It maintains a bit table to say whether or not an optimisation is
   possible.  The original had some problems:
   (a).	  It assumed that the memory returned by malloc() was cleared to zero.
	  This is true on a Sun, but not under Minix; small() should really
	  use calloc() instead.
   (b).   It assumed that if an optimisation was possible in pass 2, it must
	  also be possible in pass 3, and produced an assertion error if it
	  wasn't.   This is OK for optimising things like long or short branch
	  instructions on a 68000, but not for ADRs on the ARM.  A previous
	  optimisation may place an address out of 12-bit encoding range on
	  pass 3, when it was in range on pass 2.  However we have to be
	  careful here .....
 */

#define PBITTABSZ	128
static char *pbittab[PBITTABSZ];

int oursmall(int fitsmall, int gain)
{
	int bit;
	char *p;

	if (DOTSCT == NULL)
		nosect();
	if (bflag)
		return (0);
	if (nbits == BITCHUNK) {
		bitindex++;
		nbits = 0;
		if (bitindex == PBITTABSZ) {
			static int w_given;
			if (pass == PASS_1 && !w_given) {
				w_given = 1;
				warning("bit table overflow");
			}
			return (0);
		}
		if (pbittab[bitindex] == 0 && pass == PASS_1) {
			if ((pbittab[bitindex] = malloc(MEMINCR)) == 0) {
				static int w2_given;

				if (!w2_given) {
					w2_given = 1;
					warning("out of space for bit table");
				}
			}
		}
		if (pbittab[bitindex] == 0)
			return (0);
	}
	bit = 1 << (nbits & 7);
	p = pbittab[bitindex] + (nbits >> 3);
	nbits++;

	switch (pass) {
	case PASS_1:
		*p = 0;
		return (0);
	case PASS_2:
		if (fitsmall) {
			DOTGAIN += gain;
			*p |= bit;
		}
		return (fitsmall);
	case PASS_3:
		if (!(fitsmall || (*p & bit) == 0)) {
			printf("line: %ld - small failed\n", lineno);
			printf("fitsmall: %d bit: %d\n", fitsmall, (*p & bit));
			if (fitsmall)
				return (0);
			else
				serror("This one is fatal!");
		}
		return (*p & bit);
	default:
		fatal("invalid assembler pass");

	}
	UNREACHABLE_CODE;
}
