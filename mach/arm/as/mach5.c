/* $Id: mach5.c, v3.3 25-Apr-89 AJM */
/*
 * ARM machine dependent assembler helpers.
 *
 * Reworked for 32-bit ARM (ARMv4 and later) with a separate linker:
 * relocatable output (RELOCATION, not ASLD), symbolic addresses are
 * materialised through an inline literal so that only 32-bit absolute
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
 * Load the following literal word into a register:
 *
 *	LDR <reg>,[PC,#0]	; PC is the address of this instruction + 8
 *	B   .+8			; skip the literal (which sits at PC+? below)
 *	.long <value>
 *
 * The branch has a displacement of zero, so it continues at the
 * instruction after the literal.
 */
static void litload(word_t cond, int reg)
{
	emit4((long) cond | 0x059F0000L | ((long) reg << 12));
	emit4((long) cond | 0x0A000000L);
}

/* The literal itself: an absolute address or constant, relocated. */
static void litemit(short typ, valu_t val)
{
#ifdef RELOCATION
	newrelo((int) typ, RELO4);
#endif
	emit4((long) val);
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

	emit4((long) brtyp | (long) link | offset);
	return;
}

void data(long opc, long ins, valu_t val, short typ)
{
	valu_t tmpval;
	int adrflag = 0;

	if (typ == S_REG) {	/* The argument is a register */
		emit4(opc | ins | (long) val);
		return;
	}

/* An address or constant that is not known yet (or lives in another
   section) is loaded from an inline literal.  ARMv4 has no single
   instruction that can hold an arbitrary 32-bit immediate, and the
   linker can only patch whole words. */

	if ((typ & S_TYP) != S_ABS) {
		word_t cond = (word_t) (ins & 0xF0000000L);
		int rd = (int) ((ins >> 12) & 0xF);
		int rs = (int) ((ins >> 16) & 0xF);

		if (opc == 0xff || opc == MOV) {
			litload(cond, rd);
			litemit(typ, val);
			return;
		}
		if (opc == MVN) {
			litload(cond, rd);
			litemit(typ, val);
			emit4((long) cond | 0x01E00000L | ((long) rd << 12) |
			    (long) rd);
			return;
		}
		rs = scratchreg(rd, rs);
		litload(cond, rs);
		litemit(typ, val);
		emit4(opc | ins | (long) rs);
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
			emit4(opc | ins | (long) tmpval);
			return;
		}
	}

	tmpval = val;
	if (!adrflag) {		/* Don't do this for ADRs */
		if (oursmall(calcimm(&opc, &tmpval, typ), 12)) {
			emit4(opc | ins | (long) tmpval);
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
		emit4(opc | (ins & ~0x02000000L) | (long) scratch);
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
   address itself from an inline literal, then use it as the base
   register. */

	if (typ != S_REG && (typ & S_TYP) != S_ABS) {
		word_t cond = (word_t) (ins & 0xF0000000L);

		reg = (ins & 0x0000F000L) >> 12;	/* register field */
		if (opc == LDR) {
			litload(cond, (int) reg);
			litemit(typ, val);
			emit4(opc | ins | (long) 0x01000000L | (reg << 16));
			return;
		}

/* STR: we must not overwrite the register holding the value, so use a
   scratch register as the base. */

		reg2 = scratchreg((int) reg, (int) reg);
		litload(cond, (int) reg2);
		litemit(typ, val);
		emit4(opc | ins | (long) 0x01000000L | (reg2 << 16));
		return;
	}

/* If the expression was a register, then just output it and save 24
   bytes */

	if (success) {
		emit4(opc | ins | (long) val);
		return;
	}

	reg = ins & 0x0000F000;		/* Extract register from instruction */

	if (opc == LDR) {

		tmpval = val - DOTVAL - 8;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 16)) {	/* If it's +ve */
			emit4(opc | ins | tmpval | 0x018F0000);	/* PC rel, up bit */
			return;
		}

		tmpval *= -1;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 16)) {	/* If it's -ve */
			emit4(opc | ins | tmpval | 0x010F0000);	/* PC rel, no up bit */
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
			emit4(0x05100000 | ins | reg << 4);
			return;
		}
		if (oursmall((val & 0xFF000000) == 0, 4)) {
			putaddr(opc, ins & 0xFFBFFFFF, (long) val, 3);
			emit4(0x05100000 | ins | reg << 4);
			return;
		}
		putaddr(opc, ins & 0xFFBFFFFF, (long) val, 4);
		emit4(0x05100000 | ins | reg << 4);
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
			emit4(opc | ins | tmpval | 0x018F0000);	/* PC rel, up bit */
			return;
		}

		tmpval *= -1;
		if (oursmall((tmpval & 0xFFFFF000) == 0, 24)) {	/* If it's -ve */
			emit4(opc | ins | tmpval | 0x010F0000);	/* PC rel, no up bit */
			return;
		}

		if (!bflag && pass == PASS_3) {	/* Debugging info */
			/* warning("STR address extension"); */
			if (dflag)
				printf("value: %lx\n", (long) val);
		}

		opc = 0x03A00000;	/* Set opc for putaddr */

		if (oursmall((val & 0xFFFF0000) == 0, 8)) {
			emit4(0xE92C0000 | 1 << reg2);
			putaddr(opc, (ins & 0xFFBF0FFF) | reg2 << 12, (long) val, 2);
			emit4(0x05000000 | ins | reg2 << 16);
			emit4(0xE8BC0000 | 1 << reg2);
			return;
		}
		if (oursmall((val & 0xFF000000) == 0, 4)) {
			emit4(0xE92C0000 | 1 << reg2);
			putaddr(opc, (ins & 0xFFBF0FFF) | reg2 << 12, (long) val, 3);
			emit4(0x05000000 | ins | reg2 << 16);
			emit4(0xE8BC0000 | 1 << reg2);
			return;
		}
		emit4(0xE92C0000 | 1 << reg2);
		putaddr(opc, (ins & 0xFFBF0FFF) | reg2 << 12, (long) val, 4);
		emit4(0x05000000 | ins | reg2 << 16);
		emit4(0xE8BC0000 | 1 << reg2);
		return;
	}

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

	emit4(opc | ins | (val & 0x000000FF));

	tmpval = (val & 0x0000FF00) >> 8 | 0x00000C00;

/* Decide what to use for the additional instructions */

	if (opc == 0x03a00000)		/* This one is for strldr */
		opc = 0x02800000;

	if (opc == MOV)
		opc = ADD;

	if (opc == MVN)
		opc = SUB;

	if ((tmpval & 0x000000FF) != 0)
		emit4(opc | ins | reg << 4 | tmpval);
	else
		emit4(0xE1A00000);	/* No-op (MOV R0,R0; the NV condition is undefined from ARMv5 on) if a zero argument */

	if (count == 3 || count == 4) {	/* Must use three or more instructions */
		if ((val & 0xFFFF0000) != 0) {
			tmpval = (val & 0x00FF0000) >> 16 | 0x00000800;
			emit4(opc | ins | reg << 4 | tmpval);
		} else
			emit4(0xE1A00000);	/* No-op (MOV R0,R0; the NV condition is undefined from ARMv5 on) */
	}

	if (count == 4) {	/* Must use four instructions */
		if ((val & 0xFF000000) != 0) {
			tmpval = (val & 0xFF000000) >> 24 | 0x00000400;
			emit4(opc | ins | reg << 4 | tmpval);
		} else
			emit4(0xE1A00000);	/* No-op (MOV R0,R0; the NV condition is undefined from ARMv5 on) */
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
