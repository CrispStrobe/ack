/*
    The big switch on all the opcodes
*/

/* $Id$ */

#include <em_abs.h>
#include <em_mnem.h>
#include "global.h"
#include "opcode.h"
#include "text.h"
#include "trap.h"
#include "warn.h"
#include "switch.h"
#include "stack.h"
#include "data.h"
#include "io.h"

void do_instr(unsigned int opcode)
{
	switch (opcode)
	{
#define EM_OP(handler, code, kind, arg) handler(arg)
#include "DoCases" /* for the muscle */
#undef EM_OP
		case SECONDARY:
			do_instr(SEC_BASE + nextPCbyte_checked());
			break;
		case TERTIARY:
			do_instr(TERT_BASE + nextPCbyte_checked());
			break;
		default:
			wtrap(WBADOPC, EILLINS);
			break;
	}
}

/* The admission scanner uses the same operand expressions as DoCases.
 * An implicit stack operand is refused without evaluating it. */
struct inspected_instruction inspect_instr(void)
{
	unsigned int opcode = nextPCbyte_checked();
	if (opcode == SECONDARY)
		opcode = SEC_BASE + nextPCbyte_checked();
	else if (opcode == TERTIARY)
		opcode = TERT_BASE + nextPCbyte_checked();

	switch (opcode)
	{
#define EM_INSPECT_NONE(code, arg) return (struct inspected_instruction){code, 0}
#define EM_INSPECT_EXPLICIT(code, arg) return (struct inspected_instruction){code, (long)(arg)}
#define EM_INSPECT_IMPLICIT(code, arg) fatal("EM44W shared: unsupported implicit operand")
#define EM_OP(handler, code, kind, arg) EM_INSPECT_##kind(code, arg)
#include "DoCases"
#undef EM_OP
#undef EM_INSPECT_IMPLICIT
#undef EM_INSPECT_EXPLICIT
#undef EM_INSPECT_NONE
		default:
			fatal("EM44W shared: unsupported opcode %u", opcode);
	}
	UNREACHABLE_CODE;
}
