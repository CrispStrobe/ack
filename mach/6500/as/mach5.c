/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#define RCSID5 "$Id$"

/*
 * Mostek 6500 special routines.
 */

#ifdef RELOCATION
/*
 * Emit the relocation for a one-byte immediate operand.  A plain low byte
 * is RELO1; the high byte of a relocatable value (flagged S_HBYTE by the
 * .h operator in mach4.c) needs RELO1HI so led reads the byte as the high
 * half of the addend and writes the high byte of the final address.
 */
void relo_byte(expr_t exp, int n)
{
	if ((exp.typ & S_HBYTE) != 0)
		newrelo(exp.typ, RELO1HI);
	else if ((exp.typ & S_HCAR) != 0)
		newrelo(exp.typ, RELO1HC);
	else
		newrelo(exp.typ, n);
}
#endif

void branch(int opc, expr_t exp)
{
	int	dist;

	dist = exp.val - (DOTVAL + 2);
	if (pass == PASS_2 && dist > 0 && !(exp.typ & S_DOT))
		dist -= DOTGAIN;
	if (small(fitb(dist) && (exp.typ & ~S_DOT) == DOTTYP, 3)) {
		emit1(opc); emit1(dist);
	} else {
		emit1(opc^0x20); emit1(0x03);	/* Skip over ... */
		emit1(0x4C);			/* ... far jump. */
#ifdef RELOCATION
		newrelo(exp.typ, RELO2);
#endif
		emit2(exp.val);
	}
}

void code(expr_t exp, int opc1, int opc2)
{
	if (small((exp.typ & S_TYP) == S_ABS && fits_zeropage(exp.val), 1)) {
		emit1(opc1); emit1(exp.val);
	} else {
		emit1(opc2);
#ifdef RELOCATION
		newrelo(exp.typ, RELO2);
#endif
		emit2(exp.val);
	}
}
