/*
 * 8051 assembler: helpers.
 */
#define RCSID5 "$Id$"

void chk_a(int reg)
{
	if (reg != RA)
		serror("operand must be a");
}

int ri(int reg)
{
	if (reg > 1)
		serror("only r0 and r1 can be used indirectly");
	return reg & 1;
}

/* A one-byte operand: direct address, bit address or immediate. */
void emit_byte_expr(expr_t e)
{
#ifdef RELOCATION
	newrelo(e.typ, RELO1);
#endif
	emit1(e.val);
}

/* A 16-bit instruction operand, high byte first. */
void emit_abs16(expr_t e)
{
#ifdef RELOCATION
	newrelo(e.typ, RELO2 | RELBR);
#endif
	emit1((int)(e.val >> 8));
	emit1((int)e.val);
}

/* AJMP/ACALL: an 11-bit address within the 2 KB page of the next
 * instruction. The target is absolute, or a label in the same section:
 * then the page is checked from the section start here, and em_led
 * (relocation RELO8051A) checks it again at the final address. Generated
 * code uses LJMP/LCALL (mach/i51/README, section 6). */
void abs11(int opc, expr_t e)
{
	/* Labels are final only in the last pass (forward references). */
	if (pass == PASS_3 && (e.typ & S_TYP) != S_ABS && (e.typ & S_TYP) != DOTTYP)
		serror("ajmp/acall: the target must be absolute or in this section");
	else if (pass == PASS_3 && ((DOTVAL + 2) & 0xf800) != (e.val & 0xf800))
		serror("ajmp/acall target outside the 2 KB page");
#ifdef RELOCATION
	if ((e.typ & S_TYP) != S_ABS)
		newrelo(e.typ, RELO8051A);
#endif
	emit1(opc | (int)((e.val >> 3) & 0xe0));
	emit1((int)e.val);
}

/*
 * A relative branch: opcode, nprefix one-byte operands, then an 8-bit
 * displacement from the end of the instruction. If the target is out of
 * range or in another section, the branch is expanded:
 *   sjmp           -> ljmp target
 *   with inverse   -> inverse (prefix) +3; ljmp target
 *   without        -> opcode (prefix) +2; sjmp +3; ljmp target
 */
void rbranch(int opc, int inv, int nprefix, expr_t* prefix, expr_t exp)
{
	int i, sm, dist, gain;
	int shortlen = 2 + nprefix;

	if (opc == 0x80)
		gain = 1;                /* 2 -> 3 */
	else if (inv >= 0)
		gain = 3;                /* n -> n + 3 */
	else
		gain = 5;                /* n -> n + 5 */

	dist = exp.val - (DOTVAL + shortlen);
	if (pass == PASS_2 && dist > 0 && !(exp.typ & S_DOT))
		dist -= DOTGAIN;
	sm = fitb(dist);
	if ((exp.typ & ~S_DOT) != DOTTYP)
		sm = 0;
	sm = small(sm, gain);

	if (sm)
	{
		emit1(opc);
		for (i = 0; i < nprefix; i++)
			emit_byte_expr(prefix[i]);
		emit1(dist);
		return;
	}
	if (opc == 0x80)
	{
		emit1(0x02);
		emit_abs16(exp);
		return;
	}
	emit1(inv >= 0 ? inv : opc);
	for (i = 0; i < nprefix; i++)
		emit_byte_expr(prefix[i]);
	if (inv >= 0)
		emit1(3);
	else
	{
		emit1(2);
		emit1(0x80);              /* sjmp +3, over the ljmp */
		emit1(3);
	}
	emit1(0x02);
	emit_abs16(exp);
}
