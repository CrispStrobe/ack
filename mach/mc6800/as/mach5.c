/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#define RCSID5 "$Id$"

/*
 * Motorola 6800 special routines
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

/*
 * The module's part of this section has to start on a page.  A module that
 * does not ask for it is not padded.
 */
void page_align(int typ)
{
	sect_t *sp = &sect[(typ & S_TYP) - S_MIN];

	while (sp->s_lign % 256 != 0)
		sp->s_lign *= 2;
}
#endif

void branch(int opc,expr_t exp)
{
	int sm, dist;
	int saving;

	dist = exp.val - (DOTVAL + 2);
	if (pass == PASS_2 && dist > 0 && !(exp.typ & S_DOT))
		dist -= DOTGAIN;
	sm = fitb(dist);
	if ((exp.typ & ~S_DOT) != DOTTYP)
		sm = 0;
	if (opc == 0x8D || opc == 0x20)
		saving = 1;
	else
		saving = 3;
	if (small(sm,saving)) {
		emit1(opc);
		emit1(dist);
	} else {
		if (opc == 0x8D)		/* bsr */
			emit1(0xBD);		/* jsr */
		else {
			if (opc != 0x20) {	/* bra */

					/* reverse condition : */

				emit1(opc ^ 1);
				emit1(3);
			}
			emit1(0x7E);		/* jmp */
		}
#ifdef RELOCATION
		newrelo(exp.typ, RELO2 | RELBR);
#endif
		emit2(exp.val);
	}
}
