#include "avr.h"

/* Structural, CFG, and operand invariant verifier for the AVR back end.
 *
 * Enabled when ACK_AVR_MCG_VERIFY=1 is set in the environment (zero overhead
 * otherwise). Aborts via fatal() with the procedure name, stage, block id,
 * and instruction index on any violation. */

static bool verify_enabled(void)
{
    static int enabled = -1;

    if (enabled < 0)
    {
        const char* env = getenv("ACK_AVR_MCG_VERIFY");

        enabled = (env && env[0] && strcmp(env, "0") != 0) ? 1 : 0;
    }
    return enabled != 0;
}

static bool valid_reg(int r)
{
    return r >= 0 && r <= 31;
}

static bool valid_high_reg(int r)
{
    return r >= 16 && r <= 31;
}

static bool valid_even_reg(int r)
{
    return r >= 0 && r <= 30 && (r & 1) == 0;
}

static bool valid_adiw_reg(int r)
{
    return r == 24 || r == 26 || r == 28 || r == 30;
}

static void check_insn(const struct code* code, const struct block* b,
    int idx, const struct insn* insn, const char* stage)
{
    const char* why = NULL;

    if (insn->op < OP_NONE || insn->op > OP_ICALL)
        why = "instruction opcode out of range";
    else if (code->lowered && (insn->op == OP_LDF || insn->op == OP_STF
        || insn->op == OP_LEAF || insn->op == OP_LDP || insn->op == OP_STP))
        why = "unlowered frame/pointer pseudo instruction after avr_lower";
    else
    {
        switch (insn->op)
        {
            case OP_NONE:
            case OP_ASP:
            case OP_GETSPZ:
            case OP_ENTER:
                break;

            case OP_MOV:
            case OP_ADD:
            case OP_ADC:
            case OP_SUB:
            case OP_SBC:
            case OP_AND:
            case OP_OR:
            case OP_EOR:
            case OP_SX:
            case OP_MUL:
            case OP_CP:
            case OP_CPC:
                if (!valid_reg(insn->d) || !valid_reg(insn->s))
                    why = "register operand out of range 0..31";
                break;

            case OP_MOVW:
                if (!valid_even_reg(insn->d) || !valid_even_reg(insn->s))
                    why = "MOVW requires even register pairs 0..30";
                break;

            case OP_LDI:
            case OP_SUBI:
            case OP_SBCI:
            case OP_ANDI:
            case OP_ORI:
            case OP_CPI:
                if (!valid_high_reg(insn->d))
                    why = "immediate instruction requires high register r16..r31";
                break;

            case OP_LDLO:
            case OP_LDHI:
                if (!valid_high_reg(insn->d))
                    why = "symbol byte load requires high register r16..r31";
                else if (!insn->sym || !insn->sym[0])
                    why = "symbol byte load missing symbol name";
                break;

            case OP_LDF:
            case OP_LDG:
            case OP_LDZ:
            case OP_LDY:
            case OP_LDX:
            case OP_LDXP:
            case OP_POP:
            case OP_COM:
            case OP_NEG:
            case OP_INC:
            case OP_DEC:
            case OP_SWAP:
            case OP_LSL:
            case OP_ROL:
            case OP_LSR:
            case OP_ROR:
            case OP_ASR:
            case OP_TST:
                if (!valid_reg(insn->d))
                    why = "destination register out of range 0..31";
                break;

            case OP_STF:
            case OP_STG:
            case OP_STZ:
            case OP_STY:
            case OP_STX:
            case OP_STXP:
            case OP_PUSH:
                if (!valid_reg(insn->s))
                    why = "source register out of range 0..31";
                break;

            case OP_LEAF:
            case OP_GETSP:
            case OP_GETFP:
            case OP_ADDW:
                if (!valid_reg(insn->d) || !valid_reg(insn->d2))
                    why = "pair destination registers out of range 0..31";
                break;

            case OP_LDP:
                if (!valid_reg(insn->d) || !valid_reg(insn->s) || !valid_reg(insn->s2))
                    why = "LDP registers out of range 0..31";
                break;

            case OP_STP:
                if (!valid_reg(insn->d) || !valid_reg(insn->d2) || !valid_reg(insn->s))
                    why = "STP registers out of range 0..31";
                break;

            case OP_SETSP:
            case OP_ADDSP:
            case OP_SUBSP:
            case OP_SETFP:
            case OP_ICALL:
                if (!valid_reg(insn->s) || !valid_reg(insn->s2))
                    why = "pair source registers out of range 0..31";
                break;

            case OP_SBI:
            case OP_CBI:
                if (insn->d < 0 || insn->d > 7 || insn->k < 0 || insn->k > 31)
                    why = "SBI/CBI bit or I/O address out of range";
                break;

            case OP_ADIW:
                if (!valid_adiw_reg(insn->d) || insn->k < -63 || insn->k > 63)
                    why = "ADIW requires r24/r26/r28/r30 and k in -63..63";
                break;

            case OP_CALL:
                if (!insn->sym || !insn->sym[0])
                    why = "OP_CALL missing target symbol";
                break;
        }
    }

    if (why)
        fatal("avr verify [%s] %s block %d insn %d (op=%d): %s",
            stage, code->name ? code->name : "<anon>", b->id, idx,
            (int)insn->op, why);
}

void avr_verify(struct code* code, const char* stage)
{
    uint8_t* seen;
    int i, j;

    if (!verify_enabled())
        return;

    if (!code)
        fatal("avr verify [%s]: NULL code", stage);
    if (code->blocks.count <= 0)
        fatal("avr verify [%s] %s: procedure has no basic blocks",
            stage, code->name ? code->name : "<anon>");
    if (!code->entry)
        fatal("avr verify [%s] %s: NULL entry block",
            stage, code->name ? code->name : "<anon>");
    if (code->nextid <= 0)
        fatal("avr verify [%s] %s: non-positive nextid %d",
            stage, code->name ? code->name : "<anon>", code->nextid);

    seen = calloc((size_t)code->nextid, 1);
    if (!seen)
        fatal("out of memory");

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (!b)
            fatal("avr verify [%s] %s: NULL block at index %d",
                stage, code->name ? code->name : "<anon>", i);
        if (b->id < 0 || b->id >= code->nextid)
            fatal("avr verify [%s] %s: block id %d out of range 0..%d",
                stage, code->name ? code->name : "<anon>", b->id, code->nextid - 1);
        if (seen[b->id])
            fatal("avr verify [%s] %s: duplicate block id %d",
                stage, code->name ? code->name : "<anon>", b->id);
        seen[b->id] = 1;

        if (b->count < 0 || b->count > b->max)
            fatal("avr verify [%s] %s block %d: invalid insn count %d (max %d)",
                stage, code->name ? code->name : "<anon>", b->id, b->count, b->max);
        if (b->count > 0 && !b->code)
            fatal("avr verify [%s] %s block %d: NULL code buffer with count %d",
                stage, code->name ? code->name : "<anon>", b->id, b->count);

        for (j = 0; j < b->count; j++)
            check_insn(code, b, j, &b->code[j], stage);
    }

    if (code->entry->id < 0 || code->entry->id >= code->nextid || !seen[code->entry->id])
        fatal("avr verify [%s] %s: entry block %d not in block list",
            stage, code->name ? code->name : "<anon>", code->entry->id);

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        switch (b->term)
        {
            case TERM_JMP:
                if (!b->t || b->t->id < 0 || b->t->id >= code->nextid || !seen[b->t->id])
                    fatal("avr verify [%s] %s block %d: TERM_JMP target missing from CFG",
                        stage, code->name ? code->name : "<anon>", b->id);
                break;

            case TERM_CMP:
                if (code->lowered)
                    fatal("avr verify [%s] %s block %d: unlowered TERM_CMP after avr_lower",
                        stage, code->name ? code->name : "<anon>", b->id);
                if (!b->t || !b->f || b->t->id < 0 || b->t->id >= code->nextid
                    || b->f->id < 0 || b->f->id >= code->nextid
                    || !seen[b->t->id] || !seen[b->f->id])
                    fatal("avr verify [%s] %s block %d: TERM_CMP target missing from CFG",
                        stage, code->name ? code->name : "<anon>", b->id);
                if (b->cc == CC_BS || b->cc == CC_BC)
                {
                    if (!valid_reg(b->a[0]) || b->k > 7)
                        fatal("avr verify [%s] %s block %d: invalid bit-test compare",
                            stage, code->name ? code->name : "<anon>", b->id);
                }
                else
                {
                    if (b->width < 1 || b->width > 4)
                        fatal("avr verify [%s] %s block %d: invalid TERM_CMP width %d",
                            stage, code->name ? code->name : "<anon>", b->id, b->width);
                    for (j = 0; j < b->width; j++)
                    {
                        if (!valid_reg(b->a[j]) || (!b->isconst && !valid_reg(b->b[j])))
                            fatal("avr verify [%s] %s block %d: TERM_CMP reg out of range",
                                stage, code->name ? code->name : "<anon>", b->id);
                    }
                }
                break;

            case TERM_BR:
                if (!b->t || !b->f || b->t->id < 0 || b->t->id >= code->nextid
                    || b->f->id < 0 || b->f->id >= code->nextid
                    || !seen[b->t->id] || !seen[b->f->id])
                    fatal("avr verify [%s] %s block %d: TERM_BR target missing from CFG",
                        stage, code->name ? code->name : "<anon>", b->id);
                if ((b->cc == CC_BS || b->cc == CC_BC) && (!valid_reg(b->a[0]) || b->k > 7))
                    fatal("avr verify [%s] %s block %d: invalid bit-branch operand",
                        stage, code->name ? code->name : "<anon>", b->id);
                break;

            case TERM_RET:
                break;

            case TERM_IJMP:
                if (!valid_reg(b->a[0]) || !valid_reg(b->a[1]))
                    fatal("avr verify [%s] %s block %d: TERM_IJMP regs out of range",
                        stage, code->name ? code->name : "<anon>", b->id);
                break;

            case TERM_JSYM:
                if (!b->sym || !b->sym[0])
                    fatal("avr verify [%s] %s block %d: TERM_JSYM missing symbol",
                        stage, code->name ? code->name : "<anon>", b->id);
                break;

            case TERM_NONE:
            default:
                fatal("avr verify [%s] %s block %d: invalid terminator %d",
                    stage, code->name ? code->name : "<anon>", b->id, (int)b->term);
        }
    }

    free(seen);
}
