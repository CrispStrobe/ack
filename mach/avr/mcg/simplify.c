#include "simplify_internal.h"

/* Passes over the single-byte instructions of one procedure. */

bool avr_s_changed;

/* ------------------------------------------------------------------ */
/* Copies of parameters                                                */
/* ------------------------------------------------------------------ */

/* The register allocator gives a parameter that lives across a call a spill
 * slot, although it is still where the caller put it.  Read it there.
 *
 * home[slot] is the parameter byte that every store to the slot copies. */
static int* slot_home;

#define HOME_UNSEEN 0x7fff
#define HOME_NONE 0x7ffe

/* Called for a store while the avr_s_values are known. */
void avr_s_note_slot_store(int k, int value)
{
    int index = avr_s_slot_index(avr_s_code, k);
    int home = HOME_NONE;
    int i;

    if (!slot_home || index < 0)
        return;
    for (i = 0; i < avr_s_now->cells; i++)
    {
        struct cell* c = &avr_s_now->cell[i];

        if (c->space == SPACE_FRAME && c->value == value && c->k >= 4
            && c->k != k && avr_s_slot_index(avr_s_code, c->k) >= 0
            && (home == HOME_NONE || c->k == slot_home[index]))
            home = c->k;
    }
    if (slot_home[index] == HOME_UNSEEN)
        slot_home[index] = home;
    else if (slot_home[index] != home)
        slot_home[index] = HOME_NONE;
}

static void use_parameter_homes(void)
{
    int i, j;

    /* The parameter must keep its first value. */
    for (i = 0; i < avr_s_code->blocks.count; i++)
        for (j = 0; j < avr_s_code->blocks.item[i]->count; j++)
        {
            struct insn* insn = &avr_s_code->blocks.item[i]->code[j];
            int m;

            if (insn->op == OP_STF && insn->k >= 4)
                for (m = 0; m < avr_s_slot_count; m++)
                    if (slot_home[m] == insn->k)
                        slot_home[m] = HOME_NONE;
        }
    for (i = 0; i < avr_s_code->blocks.count; i++)
        for (j = 0; j < avr_s_code->blocks.item[i]->count; j++)
        {
            struct insn* insn = &avr_s_code->blocks.item[i]->code[j];
            int index;

            if (insn->op != OP_LDF)
                continue;
            index = avr_s_slot_index(avr_s_code, insn->k);
            if (index >= 0 && insn->k < 0 && slot_home[index] < HOME_NONE)
            {
                insn->k = slot_home[index];
                avr_s_changed = true;
            }
        }
}

/* ------------------------------------------------------------------ */
/* Moves at the start of a block                                       */
/* ------------------------------------------------------------------ */

/* A block that several others jump to, such as the exit with the result, may
 * begin with moves.  In the blocks before it they can often be merged with
 * the instructions that make the avr_s_values.  Those that cannot are found to be
 * equal and shared again later. */
static void hoist_moves(void)
{
    int i, j, m;

    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];
        int count = 0;

        if (b == avr_s_code->entry || b->pinned || b->prevs.count < 2)
            continue;
        while (count < b->count && b->code[count].op == OP_MOV && count < 4)
            count++;
        if (!count)
            continue;
        for (j = 0; j < b->prevs.count; j++)
            if (b->prevs.item[j]->term != TERM_JMP || b->prevs.item[j] == b)
                break;
        if (j < b->prevs.count)
            continue;
        for (j = 0; j < b->prevs.count; j++)
            for (m = 0; m < count; m++)
                *avr_add(b->prevs.item[j], OP_NONE, 0, 0, 0) = b->code[m];
        while (count--)
            avr_remove(b, 0);
        avr_s_changed = true;
    }
}

/* ------------------------------------------------------------------ */
/* Renaming                                                            */
/* ------------------------------------------------------------------ */

static regset_t substitute(regset_t set, const int* from, const int* to,
    const bool* active, int count)
{
    regset_t result = set;
    int i;

    for (i = 0; i < count; i++)
        if (active[i])
            result &= ~R(from[i]);
    for (i = 0; i < count; i++)
        if (active[i] && (set & R(from[i])))
            result |= R(to[i]);
    return result;
}

static bool needs_high_register(enum op op)
{
    switch (op)
    {
        case OP_LDI:
        case OP_LDLO:
        case OP_LDHI:
        case OP_ADDW:
        case OP_LEAF: /* becomes a move and OP_ADDW */
        case OP_SUBI:
        case OP_SBCI:
        case OP_ANDI:
        case OP_ORI:
        case OP_CPI:
            return true;

        default:
            return false;
    }
}

/* Rename registers in the operands of insn.  Returns false when the machine
 * instruction cannot take the new ones. */
static bool rename_insn(struct insn* insn, const int* from, const int* to,
    const bool* active, int count, bool only_result)
{
    struct insn old = *insn;
    regset_t uses, defs, newuses, newdefs;
    bool d2 = false, s = false, s2 = false, d = true;
    int i;

    switch (insn->op)
    {
        case OP_MOV: case OP_SX:
        case OP_ADD: case OP_ADC: case OP_SUB: case OP_SBC:
        case OP_AND: case OP_OR: case OP_EOR:
        case OP_MUL: case OP_CP: case OP_CPC:
            s = true;
            break;

        case OP_PUSH: case OP_STF: case OP_STG: case OP_STZ: case OP_STY:
        case OP_STX: case OP_STXP:
            d = false;
            s = true;
            break;

        case OP_STP:
            d2 = s = true;
            break;

        case OP_LDP:
            s = s2 = true;
            break;

        case OP_LEAF: case OP_ADDW:
            d2 = true;
            break;

        case OP_LDI: case OP_LDLO: case OP_LDHI: case OP_LDF: case OP_LDG:
        case OP_LDZ: case OP_LDY: case OP_LDX: case OP_LDXP: case OP_POP:
        case OP_SUBI: case OP_SBCI: case OP_ANDI: case OP_ORI: case OP_COM:
        case OP_NEG: case OP_INC: case OP_DEC: case OP_SWAP: case OP_LSL:
        case OP_ROL: case OP_LSR: case OP_ROR: case OP_ASR: case OP_CPI:
        case OP_TST:
            break;

        default:
        {
            /* Fixed operands: acceptable only if they are not involved. */
            regset_t set = 0;

            for (i = 0; i < count; i++)
                if (active[i])
                    set |= R(from[i]) | R(to[i]);
            avr_effects(insn, &uses, &defs);
            return !((uses | defs) & set);
        }
    }

    avr_effects(&old, &uses, &defs);
    if (only_result)
        s = s2 = false;
    #define RENAME(field) \
        do { \
            for (i = 0; i < count; i++) \
                if (active[i] && old.field == from[i]) \
                { \
                    insn->field = to[i]; \
                    break; \
                } \
        } while (0)
    if (d)
        RENAME(d);
    if (d2)
        RENAME(d2);
    if (s)
        RENAME(s);
    if (s2)
        RENAME(s2);
    #undef RENAME

    /* The address may have to be made in Z before the store. */
    if ((insn->op == OP_STF || insn->op == OP_STP)
        && (insn->s == 30 || insn->s == 31))
        goto no;
    if (needs_high_register(insn->op)
        && (insn->d < 16 || ((insn->op == OP_ADDW || insn->op == OP_LEAF)
                && insn->d2 < 16)))
        goto no;

    /* Keep pairs together: they are cheaper to move and to adjust. */
    if ((d2 && old.d2 == old.d + 1 && !(old.d & 1)
            && (insn->d2 != insn->d + 1 || (insn->d & 1)))
        || (s2 && old.s2 == old.s + 1 && !(old.s & 1)
            && (insn->s2 != insn->s + 1 || (insn->s & 1))))
        goto no;

    avr_effects(insn, &newuses, &newdefs);
    if (newdefs != substitute(defs, from, to, active, count))
        goto no;
    if (newuses != (only_result ? uses
            : substitute(uses, from, to, active, count)))
        goto no;
    return true;

no:
    *insn = old;
    return false;
}

/* Moves at i (and i+1 for a pair) copy x to y, and x is dead after them.
 * Compute into y from the start. */
static bool rename_backward(struct block* b, int i, int count,
    const int* x, const int* y)
{
    struct insn* saved;
    bool active[2] = { true, true };
    int first[2] = { -1, -1 };
    int left = count;
    int j, m;
    bool ok = true;

    for (j = i - 1; j >= 0 && left; j--)
    {
        regset_t uses, defs;

        avr_effects(&b->code[j], &uses, &defs);
        for (m = 0; m < count; m++)
        {
            if (first[m] >= 0)
                continue;
            if ((defs & R(x[m])) && !(uses & R(x[m])))
            {
                if (defs & R(y[m]))
                    return false;
                first[m] = j;
                left--;
            }
            else if ((uses | defs) & R(y[m]))
                return false;
        }
    }
    if (left)
        return false;

    /* A value that is still needed under its old name cannot be renamed:
     * the other move of the pair may read it. */
    for (m = 0; m < count; m++)
        for (j = 0; j < count; j++)
            if (x[m] == y[j])
                return false;

    j = first[0];
    if (count == 2 && first[1] < j)
        j = first[1];
    saved = malloc((i - j) * sizeof(*saved));
    memcpy(saved, &b->code[j], (i - j) * sizeof(*saved));
    for (m = j; m < i && ok; m++)
    {
        /* At its first instruction only the result has the new name. */
        bool now_active[2], begins[2], any_begin = false, any = false;
        int n;

        for (n = 0; n < count; n++)
        {
            now_active[n] = active[n] && m > first[n];
            begins[n] = m == first[n];
            any_begin = any_begin || begins[n];
            any = any || now_active[n];
        }
        if (any && any_begin)
        {
            /* One half begins while the other is in avr_s_use. */
            int both[2];

            for (n = 0; n < count; n++)
                both[n] = now_active[n] || begins[n];
            {
                regset_t uses, defs;
                bool act[2] = { both[0], count == 2 ? both[1] : false };

                avr_effects(&b->code[m], &uses, &defs);
                for (n = 0; n < count; n++)
                    if (begins[n] && (uses & R(y[n])))
                        ok = false;
                if (ok)
                    ok = rename_insn(&b->code[m], x, y, act, count, false);
            }
        }
        else if (any_begin)
            ok = rename_insn(&b->code[m], x, y, begins, count, true);
        else if (any)
            ok = rename_insn(&b->code[m], x, y, now_active, count, false);
    }
    if (!ok)
        memcpy(&b->code[j], saved, (i - j) * sizeof(*saved));
    free(saved);
    return ok;
}

/* The same moves, but keep the old name for as long as the copy lives. */
static bool rename_forward(struct block* b, int i, int count,
    const int* x, const int* y)
{
    struct insn* saved;
    struct block oldterm = *b;
    bool active[2] = { true, true };
    int j, m, left = count;
    int start = i + count;
    bool ok = true;

    for (m = 0; m < count; m++)
        for (j = 0; j < count; j++)
            if (x[m] == y[j])
                return false;
    if (start > b->count)
        return false;

    saved = malloc((b->count - start + 1) * sizeof(*saved));
    memcpy(saved, &b->code[start], (b->count - start) * sizeof(*saved));
    for (j = start; j < b->count && left && ok; j++)
    {
        regset_t uses, defs;
        regset_t live = b->code[j].live;
        bool ends[2] = { false, false };

        avr_effects(&b->code[j], &uses, &defs);
        for (m = 0; m < count; m++)
        {
            if (!active[m])
                continue;
            if ((defs & R(y[m])) && !(uses & R(y[m])))
            {
                /* y gets another value here; it is not a copy any more. */
                active[m] = false;
                left--;
                continue;
            }
            if ((uses | defs) & R(x[m]))
                ok = false;
            if (!(live & R(y[m])))
                ends[m] = true;
        }
        if (!ok)
            break;
        if (active[0] || (count == 2 && active[1]))
            ok = rename_insn(&b->code[j], y, x, active, count, false);
        for (m = 0; m < count; m++)
            if (active[m] && ends[m])
            {
                active[m] = false;
                left--;
            }
    }
    if (ok && left)
    {
        /* Still live at the end: only the final compare may read it. */
        for (m = 0; m < count; m++)
            if (active[m] && ((b->liveout & R(y[m]))
                    || (b->term != TERM_CMP
                        && (avr_term_uses(avr_s_code, b) & R(y[m])))))
                ok = false;
        if (ok && b->term == TERM_CMP)
        {
            for (m = 0; m < count; m++)
                if (active[m] && (avr_term_uses(avr_s_code, b) & R(x[m])))
                    ok = false;
            for (j = 0; ok && j < b->width; j++)
                for (m = 0; m < count; m++)
                {
                    if (!active[m])
                        continue;
                    if (b->a[j] == y[m])
                        b->a[j] = x[m];
                    if (!b->isconst && b->b[j] == y[m])
                        b->b[j] = x[m];
                }
        }
    }
    if (!ok)
    {
        memcpy(&b->code[start], saved, (b->count - start) * sizeof(*saved));
        memcpy(b->a, oldterm.a, sizeof(b->a));
        memcpy(b->b, oldterm.b, sizeof(b->b));
    }
    free(saved);
    return ok;
}

/* x op= y and then the move of x to y at i, with x dead after it, is y op= x
 * for the operations where that is the same. */
static bool swap_operands(struct block* b, int i)
{
    int x = b->code[i].s;
    int y = b->code[i].d;
    int j, m;

    for (j = i - 1; j >= 0; j--)
    {
        struct insn* insn = &b->code[j];
        regset_t uses, defs;

        avr_effects(insn, &uses, &defs);
        if (!((uses | defs) & (R(x) | R(y))))
            continue;
        if ((insn->op != OP_ADD && insn->op != OP_ADC && insn->op != OP_AND
                && insn->op != OP_OR && insn->op != OP_EOR)
            || insn->d != x || insn->s != y)
            return false;
        insn->d = y;
        insn->s = x;
        for (m = j; m < i; m++)
            b->code[m].live = (b->code[m].live & ~R(x)) | R(y);
        return true;
    }
    return false;
}

static bool coalesce_at(struct block* b, int i)
{
    struct insn* insn = &b->code[i];
    int x[2], y[2];
    int count;

    for (count = 2; count >= 1; count--)
    {
        regset_t live;
        int m;
        bool ok = true;

        if (count == 2)
        {
            if (i + 1 >= b->count || insn[1].op != OP_MOV
                || (insn[0].d ^ 1) != insn[1].d || (insn[0].s ^ 1) != insn[1].s)
                continue;
        }
        live = insn[count - 1].live;
        for (m = 0; m < count; m++)
        {
            x[m] = insn[m].s;
            y[m] = insn[m].d;
            if (live & R(x[m]))
                ok = false;
        }
        if (count == 1 && x[0] == y[0])
            return false;
        if (!ok)
            continue;
        if (rename_backward(b, i, count, x, y)
            || rename_forward(b, i, count, x, y))
        {
            for (m = 0; m < count; m++)
                avr_remove(b, i);
            return true;
        }
        if (count == 1 && swap_operands(b, i))
        {
            avr_remove(b, i);
            return true;
        }
    }
    return false;
}

static void coalesce(void)
{
    int i, j;

    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];

        for (j = 0; j < b->count; j++)
            if (b->code[j].op == OP_MOV && coalesce_at(b, j))
            {
                avr_s_changed = true;
                avr_s_block_liveness(avr_s_code, b);
                j = -1;
            }
    }
}

/* The instructions as they are, for mcg -dQ. */
static void dump(const char* when)
{
    int i, j;

    if (!tracing('Q'))
        return;
    tracef('Q', "Q: %s %s\n", avr_s_code->name, when);
    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];

        tracef('Q', "Q: block %d%s in %08lx out %08lx\n", b->id,
            b->pinned ? " pinned" : "", (unsigned long)(b->livein & ALLREGS),
            (unsigned long)(b->liveout & ALLREGS));
        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];

            tracef('Q', "Q:   op %d d %d %d s %d %d k %d %s live %08lx\n",
                insn->op, insn->d, insn->d2, insn->s, insn->s2, insn->k,
                insn->sym ? insn->sym : "", (unsigned long)(insn->live & ALLREGS));
        }
        tracef('Q', "Q:   end %d cc %d width %d a %d %d b %d %d const %d %ld"
            " to %d %d\n", b->term, b->cc, b->width, b->a[0], b->a[1], b->b[0],
            b->b[1], b->isconst, (long)b->k, b->t ? b->t->id : -1,
            b->f ? b->f->id : -1);
    }
}

void avr_simplify(struct code* c)
{
    int round;

    avr_s_code = c;
    for (round = 0; round < 20; round++)
    {
        avr_s_changed = false;
        avr_flow(avr_s_code);
        avr_liveness(avr_s_code);
        dump("before avr_s_propagate");
        if (!avr_s_code->lowered)
        {
            int i;

            slot_home = malloc((avr_s_slot_count + 1) * sizeof(*slot_home));
            for (i = 0; i < avr_s_slot_count; i++)
                slot_home[i] = HOME_UNSEEN;
        }
        avr_s_propagate();
        if (slot_home)
        {
            use_parameter_homes();
            free(slot_home);
            slot_home = NULL;
        }
        dump("after avr_s_propagate");
        avr_flow(avr_s_code);
        avr_liveness(avr_s_code);
        if (round == 1 && !avr_s_code->lowered)
        {
            hoist_moves();
            avr_liveness(avr_s_code);
        }
        coalesce();
        avr_liveness(avr_s_code);
        if (!avr_s_changed)
            break;
    }
}
