#include "simplify_internal.h"

/* What an instruction reads and writes.  A pseudo instruction also writes the
 * scratch registers that its final form may need. */

static const struct
{
    const char* name;
    regset_t uses;
    int pops;    /* bytes of arguments that it drops; -1 is unknown */
} helpers[] = {
    { ".dvi2", PAIR(24) | PAIR(22), 0 },
    { ".dvu2", PAIR(24) | PAIR(22), 0 },
    { ".rmi2", PAIR(24) | PAIR(22), 0 },
    { ".rmu2", PAIR(24) | PAIR(22), 0 },
    { ".asl2", PAIR(24) | R(22), 0 },
    { ".asr2", PAIR(24) | R(22), 0 },
    { ".lsr2", PAIR(24) | R(22), 0 },
    { ".mu4", (regset_t)0xff << 16, 0 },
    { ".dvi4", (regset_t)0xff << 16, 0 },
    { ".dvu4", (regset_t)0xff << 16, 0 },
    { ".rmi4", (regset_t)0xff << 16, 0 },
    { ".rmu4", (regset_t)0xff << 16, 0 },
    { ".asl4", (regset_t)0x1f << 16, 0 },
    { ".asr4", (regset_t)0x1f << 16, 0 },
    { ".lsr4", (regset_t)0x1f << 16, 0 },
    { ".bls4", 0, 6 },
    { ".trp", PAIR(24), 0 },
};

static int find_helper(const char* sym)
{
    int i;

    if (sym[0] == '.')
        for (i = 0; i < (int)(sizeof(helpers) / sizeof(*helpers)); i++)
            if (strcmp(helpers[i].name, sym) == 0)
                return i;
    return -1;
}

void avr_effects(const struct insn* insn, regset_t* uses, regset_t* defs)
{
    regset_t u = 0, d = 0;
    regset_t z = PAIR(30);

    switch (insn->op)
    {
        case OP_NONE:
            break;

        case OP_MOV:
            u = R(insn->s);
            d = R(insn->d);
            break;

        case OP_MOVW:
            u = PAIR(insn->s);
            d = PAIR(insn->d);
            break;

        case OP_LDI:
        case OP_LDLO:
        case OP_LDHI:
        case OP_LDG:
        case OP_POP:
            d = R(insn->d);
            break;

        case OP_LDY:
            u = PAIR(28);
            d = R(insn->d);
            break;

        case OP_STY:
            u = PAIR(28) | R(insn->s);
            break;

        case OP_STG:
        case OP_PUSH:
            u = R(insn->s);
            break;

        case OP_LDF:
            d = R(insn->d) | z | FLAGS;
            break;

        case OP_STF:
            u = R(insn->s);
            d = z | FLAGS;
            break;

        case OP_LEAF:
            d = R(insn->d) | R(insn->d2) | FLAGS;
            break;

        case OP_LDP:
            u = R(insn->s) | R(insn->s2);
            d = R(insn->d) | FLAGS;
            /* A base that is already in Z stays there. */
            if (insn->s != 30 || insn->s2 != 31 || insn->k < 0 || insn->k > 63)
                d |= z;
            break;

        case OP_STP:
            u = R(insn->d) | R(insn->d2) | R(insn->s);
            d = FLAGS;
            if (insn->d != 30 || insn->d2 != 31 || insn->k < 0 || insn->k > 63)
                d |= z;
            break;

        case OP_LDZ:
            u = z;
            d = R(insn->d);
            break;

        case OP_STZ:
            u = z | R(insn->s);
            break;

        case OP_LDX:
            u = PAIR(26);
            d = R(insn->d);
            break;

        case OP_STX:
            u = PAIR(26) | R(insn->s);
            break;

        case OP_LDXP:
            u = PAIR(26);
            d = R(insn->d) | PAIR(26);
            break;

        case OP_STXP:
            u = PAIR(26) | R(insn->s);
            d = PAIR(26);
            break;

        case OP_SBI:
        case OP_CBI:
            break;

        case OP_ASP:
        case OP_ENTER:
            d = R(0) | z | FLAGS;
            break;

        case OP_GETSPZ:
            d = z;
            break;

        case OP_GETSP:
        case OP_GETFP:
            d = R(insn->d) | R(insn->d2) | FLAGS;
            break;

        case OP_SETSP:
        case OP_ADDSP:
        case OP_SUBSP:
            u = R(insn->s) | R(insn->s2);
            d = R(0) | z | FLAGS;
            break;

        case OP_SETFP:
            u = R(insn->s) | R(insn->s2);
            d = PAIR(28);
            break;

        case OP_ADDW:
        case OP_ADIW:
            u = R(insn->d) | R(insn->d2);
            d = u | FLAGS;
            break;

        case OP_ADD:
        case OP_SUB:
            u = R(insn->d) | R(insn->s);
            d = R(insn->d) | FLAGS;
            break;

        case OP_ADC:
            u = R(insn->d) | R(insn->s) | FLAG_C;
            d = R(insn->d) | FLAGS;
            break;

        case OP_SBC:
            u = R(insn->d) | R(insn->s) | FLAGS;
            d = R(insn->d) | FLAGS;
            break;

        case OP_AND:
        case OP_OR:
        case OP_EOR:
            u = R(insn->d) | R(insn->s);
            d = R(insn->d) | FLAG_Z;
            break;

        case OP_ANDI:
        case OP_ORI:
        case OP_INC:
        case OP_DEC:
            u = R(insn->d);
            d = u | FLAG_Z;
            break;

        case OP_SWAP:
            u = d = R(insn->d);
            break;

        case OP_SUBI:
        case OP_COM:
        case OP_NEG:
        case OP_LSL:
        case OP_LSR:
        case OP_ASR:
            u = R(insn->d);
            d = u | FLAGS;
            break;

        case OP_SBCI:
            u = R(insn->d) | FLAGS;
            d = R(insn->d) | FLAGS;
            break;

        case OP_ROL:
        case OP_ROR:
            u = R(insn->d) | FLAG_C;
            d = R(insn->d) | FLAGS;
            break;

        case OP_SX:
            u = R(insn->s);
            d = R(insn->d) | FLAGS;
            break;

        case OP_MUL:
            u = R(insn->d) | R(insn->s);
            d = PAIR(0) | FLAGS;
            break;

        case OP_CP:
            u = R(insn->d) | R(insn->s);
            d = FLAGS;
            break;

        case OP_CPC:
            u = R(insn->d) | R(insn->s) | FLAGS;
            d = FLAGS;
            break;

        case OP_CPI:
            u = R(insn->d);
            d = FLAGS;
            break;

        case OP_TST:
            u = R(insn->d);
            d = FLAG_Z;
            break;

        case OP_CALL:
        {
            int helper = find_helper(insn->sym);

            if (helper >= 0)
                u = helpers[helper].uses;
            else if (insn->sym[0] == '.')
                u = PAIR(24);
            d = VOLATILE_REGS | FLAGS;
            break;
        }

        case OP_ICALL:
            u = R(insn->s) | R(insn->s2);
            d = VOLATILE_REGS | FLAGS;
            break;

    }
    *uses = u;
    *defs = d;
}

/* The change in the number of bytes on the stack. */
int avr_stack_effect(const struct insn* insn, bool* known)
{
    *known = true;
    switch (insn->op)
    {
        case OP_PUSH:
            return 1;

        case OP_POP:
            return -1;

        case OP_ASP:
            return -insn->k;

        case OP_CALL:
            if (insn->sym[0] == '.')
            {
                int helper = find_helper(insn->sym);

                if (helper < 0)
                    *known = false;
                else
                    return -helpers[helper].pops;
            }
            return 0;

        case OP_SETSP:
        case OP_ADDSP:
        case OP_SUBSP:
            *known = false;
            return 0;

        default:
            return 0;
    }
}

regset_t avr_term_uses(struct code* code, struct block* b)
{
    regset_t u = 0;
    int i;

    switch (b->term)
    {
        case TERM_CMP:
            for (i = 0; i < b->width; i++)
            {
                u |= R(b->a[i]);
                if (!b->isconst)
                    u |= R(b->b[i]);
            }
            break;

        case TERM_BR:
            if (b->cc == CC_BS || b->cc == CC_BC)
                u = R(b->a[0]);
            else
                u = (b->cc == CC_LTU || b->cc == CC_GEU) ? FLAG_C : FLAG_Z;
            break;

        case TERM_RET:
            if (code->retwidth)
                u = PAIR(24);
            if (code->retwidth > 2)
                u |= PAIR(6) | PAIR(8);
            u |= PAIR(28);
            if (code->lowered)
                u |= SAVED_REGS;
            break;

        case TERM_IJMP:
            /* A gto keeps the function result area. */
            u = R(b->a[0]) | R(b->a[1]) | PAIR(24) | PAIR(6) | PAIR(8)
                | PAIR(28) | SAVED_REGS;
            break;

        case TERM_JSYM:
            u = PAIR(24) | PAIR(28) | SAVED_REGS;
            break;

        default:
            break;
    }
    return u;
}

/* ------------------------------------------------------------------ */
/* Private frame bytes: no pointer can reach them.                     */
/* ------------------------------------------------------------------ */

int avr_s_slot_base, avr_s_slot_count;

static bool is_spill(struct code* code, int k)
{
    return k < -code->locals && k >= -(code->locals + code->spills);
}

bool avr_s_is_volatile_local(struct code* code, int k)
{
    int i;

    for (i = 0; i < code->vlocals.count; i++)
        if (k >= code->vlocals.item[i]->start && k < code->vlocals.item[i]->end)
            return true;
    return false;
}

bool avr_s_is_private(struct code* code, int k)
{
    int i;

    if (is_spill(code, k))
        return true;
    if (code->uses_fp || avr_s_is_volatile_local(code, k))
        return false;
    if (!code->addresses_frame)
        return k < 0 || k >= 4;
    for (i = 0; i < code->private.count; i++)
        if (k >= code->private.item[i]->start && k < code->private.item[i]->end)
            return true;
    return false;
}

int avr_s_slot_index(struct code* code, int k)
{
    int index = k + avr_s_slot_base;

    if (index < 0 || index >= avr_s_slot_count || !avr_s_is_private(code, k))
        return -1;
    return index;
}

static void scan_frame(struct code* code)
{
    int i, j;

    code->addresses_frame = code->uses_fp;
    avr_s_slot_base = code->locals + code->spills;
    avr_s_slot_count = avr_s_slot_base;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];

            if (insn->op == OP_LEAF)
                code->addresses_frame = true;
            if ((insn->op == OP_LDF || insn->op == OP_STF)
                && insn->k + avr_s_slot_base >= avr_s_slot_count)
                avr_s_slot_count = insn->k + avr_s_slot_base + 1;
        }
    }
}

/* ------------------------------------------------------------------ */
/* Flow graph                                                          */
/* ------------------------------------------------------------------ */

static int successors(struct block* b, struct block** out)
{
    int n = 0;

    if (b->term == TERM_JMP || b->term == TERM_CMP || b->term == TERM_BR)
        out[n++] = b->t;
    if (b->term == TERM_CMP || b->term == TERM_BR)
        out[n++] = b->f;
    return n;
}

avr_block_array_t avr_s_order; /* reverse postorder */

static void visit_postorder(struct block* b)
{
    /* The depth is bounded by the number of blocks in one procedure, but a
     * large main program has thousands; avr_s_use an explicit stack. */
    static struct { struct block* b; int next; }* stack;
    static int max;
    int top = 0;

    #define ENTER_BLOCK(x) \
        do { \
            if (top == max) \
            { \
                max = max ? max * 2 : 64; \
                stack = realloc(stack, max * sizeof(*stack)); \
                if (!stack) \
                    fatal("out of memory"); \
            } \
            stack[top].b = (x); \
            stack[top++].next = 0; \
            (x)->visited = true; \
        } while (0)

    ENTER_BLOCK(b);
    while (top)
    {
        struct block* next[2];
        int n = successors(stack[top - 1].b, next);

        if (stack[top - 1].next < n)
        {
            struct block* s = next[stack[top - 1].next++];

            if (!s->visited)
                ENTER_BLOCK(s);
        }
        else
            array_append(&avr_s_order, stack[--top].b);
    }
    #undef ENTER_BLOCK
}

void avr_find_prevs(struct code* code)
{
    int i, j;

    for (i = 0; i < code->blocks.count; i++)
    {
        code->blocks.item[i]->visited = false;
        code->blocks.item[i]->prevs.count = 0;
    }
    avr_s_order.count = 0;
    for (i = code->blocks.count - 1; i >= 0; i--)
        if (code->blocks.item[i]->pinned && !code->blocks.item[i]->visited)
            visit_postorder(code->blocks.item[i]);
    if (!code->entry->visited)
        visit_postorder(code->entry);
    for (i = 0, j = avr_s_order.count - 1; i < j; i++, j--)
    {
        struct block* b = avr_s_order.item[i];

        avr_s_order.item[i] = avr_s_order.item[j];
        avr_s_order.item[j] = b;
    }

    /* Drop what cannot be reached. */
    for (i = j = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (!b->visited)
        {
            avr_s_changed = true;
            continue;
        }
        code->blocks.item[j++] = b;
    }
    code->blocks.count = j;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];
        struct block* next[2];
        int n = successors(b, next);

        for (j = 0; j < n; j++)
            array_append(&next[j]->prevs, b);
    }
}

/* Follow blocks that only jump. */
static struct block* final_target(struct block* b)
{
    int limit = 1000;

    while (b->count == 0 && b->term == TERM_JMP && b->t != b && limit--)
        b = b->t;
    return b;
}

void avr_flow(struct code* code)
{
    bool again = true;
    int i, j;

    while (again)
    {
        again = false;
        for (i = 0; i < code->blocks.count; i++)
        {
            struct block* b = code->blocks.item[i];
            struct block* target;

            if (b->term == TERM_JMP || b->term == TERM_CMP || b->term == TERM_BR)
            {
                target = final_target(b->t);
                if (target != b->t)
                {
                    b->t = target;
                    again = true;
                }
            }
            if (b->term == TERM_CMP || b->term == TERM_BR)
            {
                target = final_target(b->f);
                if (target != b->f)
                {
                    b->f = target;
                    again = true;
                }
                if (b->t == b->f)
                {
                    b->term = TERM_JMP;
                    again = true;
                }
            }
        }

        avr_find_prevs(code);

        /* Append a block to its only predecessor. */
        for (i = 0; i < code->blocks.count; i++)
        {
            struct block* b = code->blocks.item[i];
            struct block* next = b->t;

            if (b->term != TERM_JMP || next == b || next->prevs.count != 1
                || next->pinned || next == code->entry)
                continue;
            for (j = 0; j < next->count; j++)
            {
                struct insn* insn = avr_add(b, OP_NONE, 0, 0, 0);
                *insn = next->code[j];
            }
            b->term = next->term;
            b->cc = next->cc;
            b->width = next->width;
            memcpy(b->a, next->a, sizeof(b->a));
            memcpy(b->b, next->b, sizeof(b->b));
            b->isconst = next->isconst;
            b->k = next->k;
            b->t = next->t;
            b->f = next->f;
            b->sym = next->sym;
            /* Leave the old block unreachable. */
            next->count = 0;
            next->term = TERM_RET;
            next->prevs.count = 0;
            {
                struct block* s[2];
                int n = successors(b, s);
                int m;

                for (j = 0; j < n; j++)
                    for (m = 0; m < s[j]->prevs.count; m++)
                        if (s[j]->prevs.item[m] == next)
                            s[j]->prevs.item[m] = b;
            }
            again = true;
            i--;
        }
        if (again)
        {
            avr_s_changed = true;
            avr_find_prevs(code);
        }
    }
}

/* ------------------------------------------------------------------ */
/* Liveness and dead code                                              */
/* ------------------------------------------------------------------ */

static bool has_side_effects(struct code* code, struct insn* insn)
{
    switch (insn->op)
    {
        case OP_STF: /* the caller checks private bytes */
        case OP_STG:
        case OP_STP:
        case OP_STZ:
        case OP_STY:
        case OP_STX:
        case OP_STXP:
        case OP_SBI:
        case OP_CBI:
        case OP_PUSH:
        case OP_POP:
        case OP_ASP:
        case OP_SETSP:
        case OP_ADDSP:
        case OP_SUBSP:
        case OP_SETFP:
        case OP_ENTER:
        case OP_CALL:
        case OP_ICALL:
            return true;

        case OP_LDG:
            return code->has_volatile || !insn->sym;

        case OP_LDP:
        case OP_LDZ:
        case OP_LDX:
        case OP_LDXP:
            return code->has_volatile;

        case OP_LDF:
            return avr_s_is_volatile_local(code, insn->k);

        case OP_LDY:
            /* The place in the frame is no longer known. */
            return code->vlocals.count > 0;

        default:
            return false;
    }
}

/* Walk back through a block.  With `sweep', drop dead instructions and note
 * the live registers after each instruction that stays. */
static void walk_back(struct code* code, struct block* b,
    regset_t* live, uint8_t* slots, const uint8_t* landing, bool sweep)
{
    int i, j;

    *live |= avr_term_uses(code, b);
    for (i = b->count - 1; i >= 0; i--)
    {
        struct insn* insn = &b->code[i];
        regset_t uses, defs;
        int slot = -1;

        avr_effects(insn, &uses, &defs);
        if (insn->op == OP_STF || insn->op == OP_LDF)
            slot = avr_s_slot_index(code, insn->k);

        if (sweep)
        {
            regset_t results = defs;
            bool dead;

            /* Scratch registers are not results. */
            if (insn->op == OP_LDF || insn->op == OP_LDP)
                results = R(insn->d);
            else if (insn->op == OP_ADDW || insn->op == OP_LEAF)
                results = R(insn->d) | R(insn->d2);
            else if (insn->op == OP_SX)
                results = R(insn->d);

            if (insn->op == OP_STF)
                dead = slot >= 0 && !slots[slot];
            else
                dead = !has_side_effects(code, insn) && !(results & *live);
            if (insn->op == OP_NONE || dead)
            {
                avr_remove(b, i);
                avr_s_changed = true;
                continue;
            }
            insn->live = *live;
        }

        *live = (*live & ~defs) | uses;
        if (slot >= 0)
            slots[slot] = (insn->op == OP_LDF);
        if (insn->op == OP_CALL || insn->op == OP_ICALL)
            for (j = 0; j < avr_s_slot_count; j++)
                slots[j] |= landing[j];
    }
}

static uint8_t* landing; /* slots that are live where a longjmp may arrive */

/* Refresh the live sets inside one block after a change that does not
 * affect other blocks. */
void avr_s_block_liveness(struct code* code, struct block* b)
{
    regset_t live = b->liveout;
    uint8_t* slots = malloc(avr_s_slot_count + 1);

    memcpy(slots, b->slotout, avr_s_slot_count);
    walk_back(code, b, &live, slots, landing, true);
    free(slots);
}

void avr_liveness(struct code* code)
{
    uint8_t* slots;
    bool again = true;
    int i, j, k;

    avr_find_prevs(code);
    scan_frame(code);
    slots = calloc(avr_s_slot_count + 1, 1);
    free(landing);
    landing = calloc(avr_s_slot_count + 1, 1);
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        b->livein = b->liveout = 0;
        free(b->slotin);
        free(b->slotout);
        b->slotin = calloc(avr_s_slot_count + 1, 1);
        b->slotout = calloc(avr_s_slot_count + 1, 1);
    }

    while (again)
    {
        again = false;
        for (i = avr_s_order.count - 1; i >= 0; i--)
        {
            struct block* b = avr_s_order.item[i];
            struct block* next[2];
            int n = successors(b, next);
            regset_t live = 0;

            memset(slots, 0, avr_s_slot_count);
            for (j = 0; j < n; j++)
            {
                live |= next[j]->livein;
                for (k = 0; k < avr_s_slot_count; k++)
                    slots[k] |= next[j]->slotin[k];
            }
            b->liveout = live;
            memcpy(b->slotout, slots, avr_s_slot_count);
            walk_back(code, b, &live, slots, landing, false);
            if (live != b->livein || memcmp(slots, b->slotin, avr_s_slot_count) != 0)
            {
                b->livein = live;
                memcpy(b->slotin, slots, avr_s_slot_count);
                again = true;
                if (b->pinned)
                    for (k = 0; k < avr_s_slot_count; k++)
                        landing[k] |= slots[k];
            }
        }
    }

    for (i = 0; i < avr_s_order.count; i++)
        avr_s_block_liveness(code, avr_s_order.item[i]);
    free(slots);
}
