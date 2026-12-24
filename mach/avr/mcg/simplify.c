#include "avr.h"

/* Passes over the single-byte instructions of one procedure. */

static bool changed;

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

static int slot_base, slot_count;

static bool is_spill(struct code* code, int k)
{
    return k < -code->locals && k >= -(code->locals + code->spills);
}

static bool is_volatile_local(struct code* code, int k)
{
    int i;

    for (i = 0; i < code->vlocals.count; i++)
        if (k >= code->vlocals.item[i]->start && k < code->vlocals.item[i]->end)
            return true;
    return false;
}

static bool is_private(struct code* code, int k)
{
    int i;

    if (is_spill(code, k))
        return true;
    if (code->uses_fp || is_volatile_local(code, k))
        return false;
    if (!code->addresses_frame)
        return k < 0 || k >= 4;
    for (i = 0; i < code->private.count; i++)
        if (k >= code->private.item[i]->start && k < code->private.item[i]->end)
            return true;
    return false;
}

static int slot_index(struct code* code, int k)
{
    int index = k + slot_base;

    if (index < 0 || index >= slot_count || !is_private(code, k))
        return -1;
    return index;
}

static void scan_frame(struct code* code)
{
    int i, j;

    code->addresses_frame = code->uses_fp;
    slot_base = code->locals + code->spills;
    slot_count = slot_base;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];

            if (insn->op == OP_LEAF)
                code->addresses_frame = true;
            if ((insn->op == OP_LDF || insn->op == OP_STF)
                && insn->k + slot_base >= slot_count)
                slot_count = insn->k + slot_base + 1;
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

static ARRAYOF(struct block) order; /* reverse postorder */

static void visit_postorder(struct block* b)
{
    /* The depth is bounded by the number of blocks in one procedure, but a
     * large main program has thousands; use an explicit stack. */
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
            array_append(&order, stack[--top].b);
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
    order.count = 0;
    for (i = code->blocks.count - 1; i >= 0; i--)
        if (code->blocks.item[i]->pinned && !code->blocks.item[i]->visited)
            visit_postorder(code->blocks.item[i]);
    if (!code->entry->visited)
        visit_postorder(code->entry);
    for (i = 0, j = order.count - 1; i < j; i++, j--)
    {
        struct block* b = order.item[i];

        order.item[i] = order.item[j];
        order.item[j] = b;
    }

    /* Drop what cannot be reached. */
    for (i = j = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (!b->visited)
        {
            changed = true;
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
            changed = true;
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
            return is_volatile_local(code, insn->k);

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
            slot = slot_index(code, insn->k);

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
                changed = true;
                continue;
            }
            insn->live = *live;
        }

        *live = (*live & ~defs) | uses;
        if (slot >= 0)
            slots[slot] = (insn->op == OP_LDF);
        if (insn->op == OP_CALL || insn->op == OP_ICALL)
            for (j = 0; j < slot_count; j++)
                slots[j] |= landing[j];
    }
}

static uint8_t* landing; /* slots that are live where a longjmp may arrive */

/* Refresh the live sets inside one block after a change that does not
 * affect other blocks. */
static void block_liveness(struct code* code, struct block* b)
{
    regset_t live = b->liveout;
    uint8_t* slots = malloc(slot_count + 1);

    memcpy(slots, b->slotout, slot_count);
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
    slots = calloc(slot_count + 1, 1);
    free(landing);
    landing = calloc(slot_count + 1, 1);
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        b->livein = b->liveout = 0;
        free(b->slotin);
        free(b->slotout);
        b->slotin = calloc(slot_count + 1, 1);
        b->slotout = calloc(slot_count + 1, 1);
    }

    while (again)
    {
        again = false;
        for (i = order.count - 1; i >= 0; i--)
        {
            struct block* b = order.item[i];
            struct block* next[2];
            int n = successors(b, next);
            regset_t live = 0;

            memset(slots, 0, slot_count);
            for (j = 0; j < n; j++)
            {
                live |= next[j]->livein;
                for (k = 0; k < slot_count; k++)
                    slots[k] |= next[j]->slotin[k];
            }
            b->liveout = live;
            memcpy(b->slotout, slots, slot_count);
            walk_back(code, b, &live, slots, landing, false);
            if (live != b->livein || memcmp(slots, b->slotin, slot_count) != 0)
            {
                b->livein = live;
                memcpy(b->slotin, slots, slot_count);
                again = true;
                if (b->pinned)
                    for (k = 0; k < slot_count; k++)
                        landing[k] |= slots[k];
            }
        }
    }

    for (i = 0; i < order.count; i++)
        block_liveness(code, order.item[i]);
    free(slots);
}

/* ------------------------------------------------------------------ */
/* Values                                                              */
/* ------------------------------------------------------------------ */

/* Every byte has a value number.  0 to 255 are constants; the others index
 * the table below.  Equal numbers are equal bytes. */

enum value_kind
{
    VAL_OPAQUE,
    VAL_SYMLO, VAL_SYMHI,     /* lo8 and hi8 of sym+k */
    VAL_FRAMELO, VAL_FRAMEHI, /* of the address of frame[k] */
    VAL_ADDLO, VAL_ADDHI,     /* of the 16-bit value b:a plus k */
    VAL_SX,                   /* sign of a */
};

struct value
{
    enum value_kind kind;
    const char* sym;
    int k, a, b;
    int next;
};

#define VALUE_HASH 1024

static struct value* values;
static int value_count, value_max;
static int value_hash[VALUE_HASH];

static void reset_values(void)
{
    int i;

    value_count = 256;
    for (i = 0; i < VALUE_HASH; i++)
        value_hash[i] = 0;
}

static int make_value(enum value_kind kind, const char* sym, int k, int a, int b)
{
    unsigned h = 0;
    int id;

    if (kind != VAL_OPAQUE)
    {
        const char* p;

        for (p = sym; p && *p; p++)
            h = h * 31 + (unsigned char)*p;
        h = (h * 31 + (unsigned)k * 7 + (unsigned)a * 131 + (unsigned)b * 17
            + (unsigned)kind) % VALUE_HASH;
        for (id = value_hash[h]; id; id = values[id].next)
        {
            struct value* v = &values[id];

            if (v->kind == kind && v->k == k && v->a == a && v->b == b
                && (v->sym == sym || (v->sym && sym && !strcmp(v->sym, sym))))
                return id;
        }
    }
    if (value_count >= value_max)
    {
        value_max = value_max ? value_max * 2 : 4096;
        values = realloc(values, value_max * sizeof(*values));
        if (!values)
            fatal("out of memory");
    }
    id = value_count++;
    values[id].kind = kind;
    values[id].sym = sym;
    values[id].k = k;
    values[id].a = a;
    values[id].b = b;
    values[id].next = 0;
    if (kind != VAL_OPAQUE)
    {
        values[id].next = value_hash[h];
        value_hash[h] = id;
    }
    return id;
}

static int fresh(void)
{
    return make_value(VAL_OPAQUE, NULL, 0, 0, 0);
}

#define IS_CONST(v) ((v) < 256)

enum space
{
    SPACE_FRAME,
    SPACE_GLOBAL,
    SPACE_POINTER,
};

struct cell
{
    enum space space;
    const char* sym;
    int k, a, b;
    int value;
};

#define MAXCELLS 48

struct state
{
    int reg[32];
    int stamp[32]; /* when the register got its value */
    struct cell cell[MAXCELLS];
    int cells;
};

static struct code* code;
static struct state* now;
static int clock_;

static void set_reg(int r, int value)
{
    now->reg[r] = value;
    now->stamp[r] = ++clock_;
}

static struct cell* find_cell(enum space space, const char* sym, int k,
    int a, int b)
{
    int i;

    for (i = 0; i < now->cells; i++)
    {
        struct cell* c = &now->cell[i];

        if (c->space == space && c->k == k && c->a == a && c->b == b
            && (c->sym == sym || (c->sym && sym && !strcmp(c->sym, sym))))
            return c;
    }
    return NULL;
}

static void set_cell(enum space space, const char* sym, int k, int a, int b,
    int value)
{
    struct cell* c = find_cell(space, sym, k, a, b);

    if (!c)
    {
        if (now->cells == MAXCELLS)
        {
            memmove(&now->cell[0], &now->cell[1],
                (MAXCELLS - 1) * sizeof(now->cell[0]));
            now->cells--;
        }
        c = &now->cell[now->cells++];
        c->space = space;
        c->sym = sym;
        c->k = k;
        c->a = a;
        c->b = b;
    }
    c->value = value;
}

/* Forget cells that a store may have changed.  `frame' is a store to a frame
 * byte, which no global name reaches. */
static void forget_cells(bool globals, bool frame, int a, int b, bool samebase)
{
    int i, j;

    for (i = j = 0; i < now->cells; i++)
    {
        struct cell* c = &now->cell[i];
        bool drop = false;

        switch (c->space)
        {
            case SPACE_FRAME:
                drop = frame && !is_private(code, c->k);
                break;

            case SPACE_GLOBAL:
                drop = globals;
                break;

            case SPACE_POINTER:
                drop = !(samebase && c->a == a && c->b == b);
                break;
        }
        if (!drop)
            now->cell[j++] = *c;
    }
    now->cells = j;
}

/* The register that has held the value of r longest. */
static int best(int r)
{
    int v = now->reg[r];
    int found = r;
    int i;

    for (i = 0; i < 32; i++)
        if (now->reg[i] == v && now->stamp[i] < now->stamp[found])
            found = i;
    return found;
}

static int find_pair(int lo, int hi)
{
    int found = -1;
    int i;

    for (i = 0; i < 32; i += 2)
        if (now->reg[i] == lo && now->reg[i + 1] == hi
            && (found < 0 || now->stamp[i] < now->stamp[found]))
            found = i;
    return found;
}

static void best_pair(int* lo, int* hi)
{
    int p = find_pair(now->reg[*lo], now->reg[*hi]);

    if (p >= 0 && (now->stamp[p] < now->stamp[*lo] || *hi != *lo + 1 || (*lo & 1)))
    {
        if (p != *lo)
            changed = true;
        *lo = p;
        *hi = p + 1;
    }
}

static void use(int* r)
{
    int b = best(*r);

    if (b != *r)
    {
        *r = b;
        changed = true;
    }
}

/* The same for a store that may have to make its address in Z first. */
static void use_for_store(int* r)
{
    int b = best(*r);

    if (b != 30 && b != 31)
        use(r);
}

/* If the two bytes are the halves of one address, describe it. */
static bool address_of(int lo, int hi, enum value_kind* kind,
    const char** sym, int* k)
{
    if (IS_CONST(lo) && IS_CONST(hi))
    {
        *kind = VAL_OPAQUE;
        *sym = NULL;
        *k = lo | (hi << 8);
        return true;
    }
    if (IS_CONST(lo) || IS_CONST(hi))
        return false;
    if (values[lo].k != values[hi].k)
        return false;
    if (values[lo].kind == VAL_FRAMELO && values[hi].kind == VAL_FRAMEHI)
    {
        *kind = VAL_FRAMELO;
        *k = values[lo].k;
        return true;
    }
    if (values[lo].kind == VAL_SYMLO && values[hi].kind == VAL_SYMHI
        && strcmp(values[lo].sym, values[hi].sym) == 0)
    {
        *kind = VAL_SYMLO;
        *sym = values[lo].sym;
        *k = values[lo].k;
        return true;
    }
    return false;
}

/* Only the assembler of the defining module can split sym+k into lo8 and
 * hi8; a relocation for another module has no room for the whole offset. */
static bool is_local_symbol(const char* sym)
{
    const char* name = (sym[0] == '_') ? sym + 1 : sym;
    struct symbol* symbol;

    if (!symbol_exists(name))
        return false;
    symbol = symbol_get(name);
    return symbol->is_defined || symbol->proc;
}

static void add_values(int lo, int hi, int k, int* outlo, int* outhi)
{
    enum value_kind kind;
    const char* sym;
    int offset;

    if (address_of(lo, hi, &kind, &sym, &offset))
    {
        offset += k;
        if (kind == VAL_FRAMELO)
        {
            offset = (int16_t)offset;
            *outlo = make_value(VAL_FRAMELO, NULL, offset, 0, 0);
            *outhi = make_value(VAL_FRAMEHI, NULL, offset, 0, 0);
        }
        else if (kind == VAL_SYMLO)
        {
            offset = (int16_t)offset;
            *outlo = make_value(VAL_SYMLO, sym, offset, 0, 0);
            *outhi = make_value(VAL_SYMHI, sym, offset, 0, 0);
        }
        else
        {
            *outlo = offset & 0xff;
            *outhi = (offset >> 8) & 0xff;
        }
        return;
    }
    if (!IS_CONST(lo) && !IS_CONST(hi)
        && values[lo].kind == VAL_ADDLO && values[hi].kind == VAL_ADDHI
        && values[lo].k == values[hi].k && values[lo].a == values[hi].a
        && values[lo].b == values[hi].b)
    {
        k += values[lo].k;
        hi = values[lo].b;
        lo = values[lo].a;
    }
    k &= 0xffff;
    if (k == 0)
    {
        *outlo = lo;
        *outhi = hi;
        return;
    }
    *outlo = make_value(VAL_ADDLO, NULL, k, lo, hi);
    *outhi = make_value(VAL_ADDHI, NULL, k, lo, hi);
}

/* An instruction that produces value v in register d without reading memory,
 * or false when there is none as short as a load. */
static bool rematerialize(struct insn* insn, int d, int v)
{
    int i, found = -1;

    if (IS_CONST(v) && d >= 16)
    {
        insn->op = OP_LDI;
        insn->d = d;
        insn->k = v;
        return true;
    }
    for (i = 0; i < 32; i++)
        if (now->reg[i] == v && (found < 0 || now->stamp[i] < now->stamp[found]))
            found = i;
    if (found >= 0)
    {
        insn->op = OP_MOV;
        insn->d = d;
        insn->s = found;
        return true;
    }
    return false;
}

/* Turn a pointer access into a direct one where the address is known, or
 * into one through an older copy of the pointer. */
static void find_address(struct insn* insn, bool store)
{
    int* lo = store ? &insn->d : &insn->s;
    int* hi = store ? &insn->d2 : &insn->s2;
    int vlo = now->reg[*lo], vhi = now->reg[*hi];
    enum value_kind kind;
    const char* sym;
    int k;

    if (address_of(vlo, vhi, &kind, &sym, &k))
    {
        k = (k + insn->k) & 0xffff;
        if (kind == VAL_FRAMELO)
        {
            insn->op = store ? OP_STF : OP_LDF;
            insn->k = (int16_t)k;
            if (code->has_volatile && !is_volatile_local(code, insn->k))
            {
                /* The access through the pointer may be the volatile one. */
                struct range* range = calloc(1, sizeof(*range));

                range->start = insn->k;
                range->end = insn->k + 1;
                array_append(&code->vlocals, range);
            }
        }
        else
        {
            insn->op = store ? OP_STG : OP_LDG;
            insn->sym = (kind == VAL_SYMLO) ? sym : NULL;
            insn->k = insn->sym ? (int16_t)k : k;
        }
        changed = true;
        return;
    }
    if (!IS_CONST(vlo) && !IS_CONST(vhi)
        && values[vlo].kind == VAL_ADDLO && values[vhi].kind == VAL_ADDHI
        && values[vlo].k == values[vhi].k && values[vlo].a == values[vhi].a
        && values[vlo].b == values[vhi].b)
    {
        int offset = (int16_t)(values[vlo].k + insn->k);
        int p = find_pair(values[vlo].a, values[vlo].b);

        if (p >= 0 && p != 30 && offset >= 0 && offset <= 63)
        {
            *lo = p;
            *hi = p + 1;
            insn->k = offset;
            changed = true;
            return;
        }
    }
    best_pair(lo, hi);
}

/* An access through Z leaves Z alone, but the other forms may use it as
 * scratch.  Keep the access if a later one still needs Z. */
static void resolve_pointer(struct insn* insn, bool store)
{
    struct insn old = *insn;
    bool oldchanged = changed;
    regset_t uses, before, after;

    avr_effects(insn, &uses, &before);
    find_address(insn, store);
    avr_effects(insn, &uses, &after);
    if (after & ~before & PAIR(30) & insn->live)
    {
        *insn = old;
        changed = oldchanged;
    }
}

static bool flags_live(struct insn* insn)
{
    return (insn->live & FLAGS) != 0;
}

/* d op= s with constant or equal operands.  Returns true if insn changed. */
static bool fold_logic(struct block* block, int i)
{
    struct insn* insn = &block->code[i];
    int a = now->reg[insn->d];
    int b;

    if (flags_live(insn))
        return false;
    switch (insn->op)
    {
        case OP_ADD:
        case OP_SUB:
            b = now->reg[insn->s];
            if (insn->d < 16)
                return false;
            if (IS_CONST(a) && IS_CONST(b))
            {
                insn->k = (insn->op == OP_ADD ? a + b : a - b) & 0xff;
                insn->op = OP_LDI;
                return true;
            }
            if (IS_CONST(b))
            {
                insn->k = (insn->op == OP_ADD ? -b : b) & 0xff;
                insn->op = insn->k ? OP_SUBI : OP_NONE;
                insn->s = 0;
                return true;
            }
            if (IS_CONST(a) && insn->op == OP_ADD && !code->lowered)
            {
                int d = insn->d;
                regset_t live = insn->live;

                insn->op = OP_MOV;
                insn->live = live | R(d);
                if (a)
                    avr_insert(block, i + 1, OP_SUBI, d, 0, -a & 0xff)->live
                        = live;
                return true;
            }
            return false;

        case OP_AND:
        case OP_OR:
        case OP_EOR:
            b = now->reg[insn->s];
            if (!IS_CONST(b) && IS_CONST(a) && insn->d >= 16
                && insn->op != OP_EOR && a != 0 && a != 0xff && !code->lowered)
            {
                /* The constant is in d.  Move s there instead, so that the
                 * two can become one register. */
                int d = insn->d;
                enum op op = (insn->op == OP_AND) ? OP_ANDI : OP_ORI;
                regset_t live = insn->live;

                insn->op = OP_MOV;
                insn->live = live | R(d);
                avr_insert(block, i + 1, op, d, 0, a)->live = live;
                return true;
            }
            if (!IS_CONST(b) && IS_CONST(a))
            {
                if ((insn->op == OP_AND && a == 0)
                    || (insn->op == OP_OR && a == 0xff))
                {
                    insn->op = OP_NONE;
                    return true;
                }
                if ((insn->op == OP_AND && a == 0xff)
                    || (insn->op != OP_AND && a == 0))
                {
                    insn->op = OP_MOV;
                    return true;
                }
                return false;
            }
            if (!IS_CONST(b))
                return false;
            if (insn->op == OP_EOR)
            {
                if (IS_CONST(a) && insn->d >= 16)
                {
                    insn->op = OP_LDI;
                    insn->k = a ^ b;
                    return true;
                }
                if (b == 0)
                {
                    insn->op = OP_NONE;
                    return true;
                }
                if (b == 0xff)
                {
                    insn->op = OP_COM;
                    return true;
                }
                return false;
            }
            if (insn->d < 16)
            {
                if ((insn->op == OP_AND && b == 0xff)
                    || (insn->op == OP_OR && b == 0))
                {
                    insn->op = OP_NONE;
                    return true;
                }
                if ((insn->op == OP_AND && b == 0)
                    || (insn->op == OP_OR && b == 0xff))
                {
                    insn->op = OP_MOV;
                    return true;
                }
                return false;
            }
            insn->op = (insn->op == OP_AND) ? OP_ANDI : OP_ORI;
            insn->k = b;
            insn->s = 0;
            return true;

        case OP_ANDI:
        case OP_ORI:
        {
            bool and = insn->op == OP_ANDI;

            if (IS_CONST(a))
            {
                insn->k = and ? (a & insn->k) : (a | insn->k);
                insn->op = OP_LDI;
                return true;
            }
            if (insn->k == (and ? 0xff : 0))
            {
                insn->op = OP_NONE;
                return true;
            }
            if (insn->k == (and ? 0 : 0xff))
            {
                insn->op = OP_LDI;
                return true;
            }
            return false;
        }

        case OP_COM:
        case OP_LSL:
        case OP_LSR:
        case OP_ASR:
            if (!IS_CONST(a) || insn->d < 16)
                return false;
            if (insn->op == OP_COM)
                insn->k = ~a & 0xff;
            else if (insn->op == OP_LSL)
                insn->k = (a << 1) & 0xff;
            else if (insn->op == OP_LSR)
                insn->k = a >> 1;
            else
                insn->k = (a >> 1) | (a & 0x80);
            insn->op = OP_LDI;
            return true;

        default:
            return false;
    }
}

/* ADD/ADC or SUB/SBC with a constant operand becomes one ADDW. */
static bool fold_add(struct block* b, int i)
{
    struct insn* lo = &b->code[i];
    struct insn* hi = &b->code[i + 1];
    bool add = lo->op == OP_ADD;
    int k;

    if (i + 1 >= b->count || hi->op != (add ? OP_ADC : OP_SBC)
        || flags_live(hi) || lo->d < 16 || hi->d < 16 || hi->d == lo->d
        || hi->s == lo->d)
        return false;
    if (IS_CONST(now->reg[lo->s]) && IS_CONST(now->reg[hi->s]))
    {
        k = now->reg[lo->s] | (now->reg[hi->s] << 8);
        if (!add)
            k = -k;
        lo->op = OP_ADDW;
        lo->d2 = hi->d;
        lo->s = 0;
        lo->k = k & 0xffff;
        hi->op = OP_NONE;
        changed = true;
        return true;
    }
    if (add && IS_CONST(now->reg[lo->d]) && IS_CONST(now->reg[hi->d])
        && lo->s != hi->d)
    {
        int d = lo->d, d2 = hi->d;

        k = now->reg[d] | (now->reg[d2] << 8);
        lo->op = hi->op = OP_MOV;
        avr_insert(b, i + 2, OP_ADDW, d, 0, k)->d2 = d2;
        b->code[i + 2].live = b->code[i + 1].live;
        changed = true;
        return true;
    }
    return false;
}

static void clobber(regset_t defs)
{
    int r;

    for (r = 0; r < 32; r++)
        if (defs & R(r))
            set_reg(r, fresh());
}

static bool may_forward(int k)
{
    return !is_volatile_local(code, k);
}

static void load_result(struct insn* insn, enum space space, const char* sym,
    int k, int a, int b)
{
    struct cell* c = find_cell(space, sym, k, a, b);
    int v;

    if (c)
    {
        v = c->value;
        if (now->reg[insn->d] == v)
        {
            insn->op = OP_NONE;
            changed = true;
            return;
        }
        if (rematerialize(insn, insn->d, v))
            changed = true;
        set_reg(insn->d, v);
        return;
    }
    v = fresh();
    set_cell(space, sym, k, a, b, v);
    set_reg(insn->d, v);
}

/* A pseudo instruction's scratch registers, apart from its result. */
static void clobber_scratch(struct insn* insn, int except)
{
    regset_t uses, defs;

    avr_effects(insn, &uses, &defs);
    defs &= ALLREGS;
    if (except >= 0)
        defs &= ~R(except);
    clobber(defs);
}

static void note_slot_store(int k, int value);

static void visit_insn(struct block* b, int i)
{
    struct insn* insn = &b->code[i];
    regset_t uses, defs;
    int v, v2;

again:
    switch (insn->op)
    {
        case OP_NONE:
            return;

        case OP_MOV:
            use(&insn->s);
            v = now->reg[insn->s];
            if (now->reg[insn->d] == v)
            {
                insn->op = OP_NONE;
                changed = true;
                return;
            }
            if (IS_CONST(v) && insn->d >= 16 && !code->lowered)
            {
                insn->op = OP_LDI;
                insn->k = v;
                changed = true;
            }
            set_reg(insn->d, v);
            return;

        case OP_LDI:
        case OP_LDLO:
        case OP_LDHI:
            v = (insn->op == OP_LDI) ? insn->k
                : make_value(insn->op == OP_LDLO ? VAL_SYMLO : VAL_SYMHI,
                    insn->sym, insn->k, 0, 0);
            if (now->reg[insn->d] == v)
            {
                insn->op = OP_NONE;
                changed = true;
                return;
            }
            set_reg(insn->d, v);
            return;

        case OP_LDF:
            if (may_forward(insn->k))
            {
                int k = insn->k, d = insn->d;

                load_result(insn, SPACE_FRAME, NULL, k, 0, 0);
                if (insn->op == OP_LDF)
                    clobber_scratch(insn, d);
                return;
            }
            clobber_scratch(insn, -1);
            return;

        case OP_STF:
            use_for_store(&insn->s);
            v = now->reg[insn->s];
            note_slot_store(insn->k, v);
            if (may_forward(insn->k))
            {
                struct cell* c = find_cell(SPACE_FRAME, NULL, insn->k, 0, 0);

                if (c && c->value == v)
                {
                    insn->op = OP_NONE;
                    changed = true;
                    return;
                }
            }
            if (!is_private(code, insn->k))
                forget_cells(false, false, 0, 0, false);
            if (may_forward(insn->k))
                set_cell(SPACE_FRAME, NULL, insn->k, 0, 0, v);
            clobber_scratch(insn, -1);
            return;

        case OP_LDG:
            if (insn->sym && !code->has_volatile)
                load_result(insn, SPACE_GLOBAL, insn->sym, insn->k, 0, 0);
            else
                set_reg(insn->d, fresh());
            return;

        case OP_STG:
            use(&insn->s);
            v = now->reg[insn->s];
            if (insn->sym && !code->has_volatile)
            {
                struct cell* c = find_cell(SPACE_GLOBAL, insn->sym, insn->k, 0, 0);

                if (c && c->value == v)
                {
                    insn->op = OP_NONE;
                    changed = true;
                    return;
                }
            }
            forget_cells(data_has_aliases, false, 0, 0, false);
            if (insn->sym && !code->has_volatile)
                set_cell(SPACE_GLOBAL, insn->sym, insn->k, 0, 0, v);
            return;

        case OP_LDP:
            resolve_pointer(insn, false);
            if (insn->op != OP_LDP)
                goto again;
            v = now->reg[insn->s];
            v2 = now->reg[insn->s2];
            if (!code->has_volatile)
            {
                int d = insn->d;

                load_result(insn, SPACE_POINTER, NULL, insn->k, v, v2);
                if (insn->op == OP_LDP)
                    clobber_scratch(insn, d);
                return;
            }
            clobber_scratch(insn, -1);
            return;

        case OP_STP:
            use_for_store(&insn->s);
            resolve_pointer(insn, true);
            if (insn->op != OP_STP)
                goto again;
            v = now->reg[insn->d];
            v2 = now->reg[insn->d2];
            forget_cells(true, true, v, v2, true);
            if (!code->has_volatile)
                set_cell(SPACE_POINTER, NULL, insn->k, v, v2, now->reg[insn->s]);
            clobber_scratch(insn, -1);
            return;

        case OP_LEAF:
        {
            int p;

            v = make_value(VAL_FRAMELO, NULL, insn->k, 0, 0);
            v2 = make_value(VAL_FRAMEHI, NULL, insn->k, 0, 0);
            if (now->reg[insn->d] == v && now->reg[insn->d2] == v2)
            {
                insn->op = OP_NONE;
                changed = true;
                return;
            }
            p = find_pair(v, v2);
            if (p >= 0 && p != insn->d && p != insn->d2 && p + 1 != insn->d)
            {
                int d2 = insn->d2;
                regset_t live = insn->live;

                insn->op = OP_MOV;
                insn->s = p;
                insn = avr_insert(b, i + 1, OP_MOV, d2, p + 1, 0);
                insn->live = live;
                changed = true;
                set_reg(b->code[i].d, v);
                return; /* the second move is next */
            }
            set_reg(insn->d, v);
            set_reg(insn->d2, v2);
            return;
        }

        case OP_ADDW:
        {
            enum value_kind kind;
            const char* sym;
            int d = insn->d, d2 = insn->d2;
            int k;

            if ((insn->k & 0xffff) == 0)
            {
                insn->op = OP_NONE;
                changed = true;
                return;
            }
            add_values(now->reg[d], now->reg[d2], insn->k, &v, &v2);
            if (now->reg[d] == v && now->reg[d2] == v2)
            {
                insn->op = OP_NONE;
                changed = true;
                return;
            }
            if (!code->lowered && address_of(v, v2, &kind, &sym, &k))
            {
                if (kind == VAL_FRAMELO)
                {
                    insn->op = OP_LEAF;
                    insn->k = k;
                    changed = true;
                    goto again;
                }
                if (kind == VAL_OPAQUE || is_local_symbol(sym))
                {
                    regset_t live = insn->live;
                    enum op lo = (kind == VAL_OPAQUE) ? OP_LDI : OP_LDLO;
                    enum op hi = (kind == VAL_OPAQUE) ? OP_LDI : OP_LDHI;

                    if (kind == VAL_OPAQUE)
                        sym = NULL;
                    insn->op = lo;
                    insn->sym = sym;
                    insn->k = sym ? k : v;
                    insn = avr_insert(b, i + 1, hi, d2, 0, sym ? k : v2);
                    insn->sym = sym;
                    insn->live = live;
                    changed = true;
                    set_reg(d, v);
                    return;
                }
            }
            set_reg(d, v);
            set_reg(d2, v2);
            return;
        }

        case OP_ADD:
        case OP_SUB:
            use(&insn->s);
            if (fold_add(b, i))
            {
                insn = &b->code[i];
                goto again;
            }
            if ((insn->op == OP_ADD || insn->op == OP_SUB) && fold_logic(b, i))
            {
                insn = &b->code[i];
                changed = true;
                goto again;
            }
            break;

        case OP_AND:
        case OP_OR:
        case OP_EOR:
            use(&insn->s);
            /* fall through */
        case OP_ANDI:
        case OP_ORI:
        case OP_COM:
        case OP_LSL:
        case OP_LSR:
        case OP_ASR:
            if (fold_logic(b, i))
            {
                insn = &b->code[i];
                changed = true;
                goto again;
            }
            break;

        case OP_SX:
            use(&insn->s);
            v = now->reg[insn->s];
            v2 = IS_CONST(v) ? ((v & 0x80) ? 0xff : 0)
                : values[v].kind == VAL_SX ? v
                : make_value(VAL_SX, NULL, 0, v, 0);
            if (now->reg[insn->d] == v2)
            {
                insn->op = OP_NONE;
                changed = true;
                return;
            }
            if (rematerialize(insn, insn->d, v2))
            {
                changed = true;
                goto again;
            }
            set_reg(insn->d, v2);
            return;

        case OP_ADC:
        case OP_SBC:
            if (insn->s != insn->d)
                use(&insn->s);
            break;

        case OP_PUSH:
        case OP_STZ:
        case OP_STY:
        case OP_STX:
        case OP_STXP:
            use(&insn->s);
            break;

        case OP_MUL:
        case OP_CP:
        case OP_CPC:
            use(&insn->d);
            use(&insn->s);
            break;

        case OP_TST:
            use(&insn->d);
            break;

        case OP_ICALL:
        {
            enum value_kind kind;
            const char* sym;
            int k;

            if (code->lowered)
                break;
            if (address_of(now->reg[insn->s], now->reg[insn->s2], &kind, &sym, &k)
                && kind == VAL_SYMLO && k == 0)
            {
                insn->op = OP_CALL;
                insn->sym = sym;
                changed = true;
                goto again;
            }
            best_pair(&insn->s, &insn->s2);
            break;
        }

        default:
            break;
    }

    /* Everything that did not return has results we know nothing about. */
    avr_effects(insn, &uses, &defs);
    clobber(defs & ALLREGS);
    if (insn->op == OP_CALL || insn->op == OP_ICALL)
        forget_cells(true, true, 0, 0, false);
    if (insn->op == OP_STZ || insn->op == OP_STX || insn->op == OP_STXP
        || insn->op == OP_STY || insn->op == OP_SETFP)
        forget_cells(true, true, 0, 0, false);
}

/* ------------------------------------------------------------------ */
/* Compares                                                            */
/* ------------------------------------------------------------------ */

static enum cond opposite(enum cond cc)
{
    switch (cc)
    {
        case CC_EQ: return CC_NE;
        case CC_NE: return CC_EQ;
        case CC_LT: return CC_GE;
        case CC_GE: return CC_LT;
        case CC_LTU: return CC_GEU;
        case CC_GEU: return CC_LTU;
        case CC_LE: return CC_GT;
        case CC_GT: return CC_LE;
        case CC_LEU: return CC_GTU;
        case CC_GTU: return CC_LEU;
        case CC_MI: return CC_PL;
        case CC_PL: return CC_MI;
    }
    return cc;
}

/* a cc b is b swapped(cc) a. */
static enum cond swapped(enum cond cc)
{
    switch (cc)
    {
        case CC_LT: return CC_GT;
        case CC_GE: return CC_LE;
        case CC_LTU: return CC_GTU;
        case CC_GEU: return CC_LEU;
        case CC_LE: return CC_GE;
        case CC_GT: return CC_LT;
        case CC_LEU: return CC_GEU;
        case CC_GTU: return CC_LTU;
        default: return cc;
    }
}

static bool is_signed(enum cond cc)
{
    return cc == CC_LT || cc == CC_GE || cc == CC_LE || cc == CC_GT;
}

static enum cond as_unsigned(enum cond cc)
{
    switch (cc)
    {
        case CC_LT: return CC_LTU;
        case CC_GE: return CC_GEU;
        case CC_LE: return CC_LEU;
        case CC_GT: return CC_GTU;
        default: return cc;
    }
}

static bool holds(enum cond cc, long long a, long long b)
{
    switch (cc)
    {
        case CC_EQ: return a == b;
        case CC_NE: return a != b;
        case CC_LT: case CC_LTU: return a < b;
        case CC_GE: case CC_GEU: return a >= b;
        case CC_LE: case CC_LEU: return a <= b;
        case CC_GT: case CC_GTU: return a > b;
        default: fatal("avr: condition"); return false;
    }
}

static long long widen(uint32_t v, int width, bool with_sign)
{
    int shift = 64 - 8 * width;

    if (with_sign)
        return (long long)((uint64_t)v << shift) >> shift;
    return (long long)(((uint64_t)v << shift) >> shift);
}

static uint32_t mask_of(int width)
{
    return (width == 4) ? 0xffffffff : (((uint32_t)1 << (8 * width)) - 1);
}

/* Decide the compare of b with the values in `now'.  1 is true, 0 is false
 * and -1 unknown. */
static int decide(struct block* b)
{
    uint32_t left = 0;
    int i;

    if (b->term != TERM_CMP)
        return -1;
    for (i = 0; i < b->width; i++)
    {
        int v = now->reg[b->a[i]];

        if (!IS_CONST(v))
            return -1;
        left |= (uint32_t)v << (8 * i);
        if (!b->isconst && now->reg[b->b[i]] != v)
            return -1;
    }
    if (!b->isconst)
        return holds(b->cc, 0, 0);
    return holds(b->cc, widen(left, b->width, is_signed(b->cc)),
        widen(b->k, b->width, is_signed(b->cc)));
}

static void remove_compare_byte(struct block* b, int index)
{
    int i;

    for (i = index; i + 1 < b->width; i++)
    {
        b->a[i] = b->a[i + 1];
        b->b[i] = b->b[i + 1];
    }
    b->k = (b->k & (((uint32_t)1 << (8 * index)) - 1))
        | ((index == 3 ? 0 : b->k >> (8 * (index + 1))) << (8 * index));
    b->width--;
}

static void always(struct block* b, bool value)
{
    b->term = TERM_JMP;
    if (!value)
        b->t = b->f;
    b->f = NULL;
    changed = true;
}

/* All bytes but the first are the sign of the first. */
static bool is_extended(const int* r, int width)
{
    int v = now->reg[r[0]];
    int i;

    for (i = 1; i < width; i++)
    {
        int high = now->reg[r[i]];

        if (IS_CONST(v) ? (high != ((v & 0x80) ? 0xff : 0))
            : (IS_CONST(high) || values[high].kind != VAL_SX
                || values[high].a != v))
            return false;
    }
    return true;
}

static bool extends_constant(struct block* b)
{
    uint32_t mask = mask_of(b->width);

    return (b->k & mask) == ((uint32_t)(int32_t)(int8_t)(b->k & 0xff) & mask);
}

static void visit_compare(struct block* b)
{
    bool all, same;
    int i;

    for (i = 0; i < b->width; i++)
    {
        use(&b->a[i]);
        if (!b->isconst)
            use(&b->b[i]);
    }

    /* Constants go on the right. */
    if (!b->isconst)
    {
        all = true;
        for (i = 0; i < b->width; i++)
            all = all && IS_CONST(now->reg[b->a[i]]);
        if (all)
        {
            for (i = 0; i < b->width; i++)
            {
                int r = b->a[i];
                b->a[i] = b->b[i];
                b->b[i] = r;
            }
            b->cc = swapped(b->cc);
            changed = true;
        }
        all = same = true;
        for (i = 0; i < b->width; i++)
        {
            all = all && IS_CONST(now->reg[b->b[i]]);
            same = same && now->reg[b->a[i]] == now->reg[b->b[i]];
        }
        if (same)
        {
            always(b, holds(b->cc, 0, 0));
            return;
        }
        if (all)
        {
            b->isconst = true;
            b->k = 0;
            for (i = 0; i < b->width; i++)
                b->k |= (uint32_t)now->reg[b->b[i]] << (8 * i);
            changed = true;
        }
    }

    /* Only EQ, NE, LT, GE, LTU and GEU are left after this. */
    if (b->cc == CC_LE || b->cc == CC_GT || b->cc == CC_LEU || b->cc == CC_GTU)
    {
        if (!b->isconst)
        {
            for (i = 0; i < b->width; i++)
            {
                int r = b->a[i];
                b->a[i] = b->b[i];
                b->b[i] = r;
            }
            b->cc = swapped(b->cc);
        }
        else
        {
            uint32_t max = mask_of(b->width);

            if (is_signed(b->cc))
                max >>= 1;
            if ((b->k & mask_of(b->width)) == max)
            {
                always(b, b->cc == CC_LE || b->cc == CC_LEU);
                return;
            }
            b->k = (b->k + 1) & mask_of(b->width);
            b->cc = (b->cc == CC_LE) ? CC_LT : (b->cc == CC_GT) ? CC_GE
                : (b->cc == CC_LEU) ? CC_LTU : CC_GEU;
        }
        changed = true;
    }

    i = decide(b);
    if (i >= 0)
    {
        always(b, i);
        return;
    }

    /* Two sign-extended bytes compare like the bytes themselves. */
    if (b->width > 1 && is_extended(b->a, b->width)
        && (b->isconst ? extends_constant(b) : is_extended(b->b, b->width)))
    {
        b->width = 1;
        b->k &= 0xff;
        changed = true;
    }

    /* Leave out bytes that are known to be equal. */
    if (b->cc == CC_EQ || b->cc == CC_NE)
    {
        for (i = b->width - 1; i >= 0; i--)
        {
            int left = now->reg[b->a[i]];
            int right = b->isconst ? (int)((b->k >> (8 * i)) & 0xff)
                                   : now->reg[b->b[i]];

            if (left == right)
            {
                remove_compare_byte(b, i);
                changed = true;
            }
            else if (IS_CONST(left) && IS_CONST(right))
            {
                always(b, b->cc == CC_NE);
                return;
            }
        }
    }
    else
    {
        while (b->width > 1)
        {
            int left = now->reg[b->a[b->width - 1]];
            int right = b->isconst
                ? (int)((b->k >> (8 * (b->width - 1))) & 0xff)
                : now->reg[b->b[b->width - 1]];

            if (left == right)
            {
                remove_compare_byte(b, b->width - 1);
                b->cc = as_unsigned(b->cc);
                changed = true;
                continue;
            }
            if (IS_CONST(left) && IS_CONST(right))
            {
                always(b, holds(b->cc, widen(left, 1, is_signed(b->cc)),
                    widen(right, 1, is_signed(b->cc))));
                return;
            }
            break;
        }
    }

    if (b->isconst && (b->cc == CC_LTU || b->cc == CC_GEU))
    {
        if (b->k == 0)
        {
            always(b, b->cc == CC_GEU);
            return;
        }
        if (b->k == 1)
        {
            b->k = 0;
            b->cc = (b->cc == CC_LTU) ? CC_EQ : CC_NE;
            changed = true;
        }
    }
}

/* ------------------------------------------------------------------ */
/* Forward pass                                                        */
/* ------------------------------------------------------------------ */

static void replace_value(struct state* state, int from, int to)
{
    int i;

    for (i = 0; i < 32; i++)
        if (state->reg[i] == from)
            state->reg[i] = to;
    for (i = 0; i < state->cells; i++)
        if (state->cell[i].value == from)
            state->cell[i].value = to;
}

/* Taking the edge from b to next may say what the compared bytes are. */
static void learn_from_edge(struct state* state, struct block* b,
    struct block* next)
{
    int i;

    if (b->term != TERM_CMP || !b->isconst || b->t == b->f)
        return;
    if (!((b->cc == CC_EQ && next == b->t) || (b->cc == CC_NE && next == b->f)))
        return;
    for (i = 0; i < b->width; i++)
    {
        int v = state->reg[b->a[i]];

        if (!IS_CONST(v))
            replace_value(state, v, (int)((b->k >> (8 * i)) & 0xff));
    }
}

static void start_state(struct block* b)
{
    int i, j, m;

    now->cells = 0;
    for (i = 0; i < 32; i++)
        set_reg(i, fresh());
    if (b == code->entry || b->pinned || b->prevs.count == 0)
        return;
    for (i = 0; i < b->prevs.count; i++)
        if (!b->prevs.item[i]->endstate)
            return;

    for (i = 0; i < b->prevs.count; i++)
    {
        struct block* prev = b->prevs.item[i];
        struct state other = *(struct state*)prev->endstate;

        learn_from_edge(&other, prev, b);
        if (i == 0)
        {
            *now = other;
            continue;
        }
        for (j = 0; j < 32; j++)
        {
            if (now->reg[j] != other.reg[j])
                now->reg[j] = fresh();
            if (other.stamp[j] > now->stamp[j])
                now->stamp[j] = other.stamp[j];
        }
        for (j = m = 0; j < now->cells; j++)
        {
            struct cell* c = &now->cell[j];
            struct state* saved = now;
            struct cell* d;

            now = &other;
            d = find_cell(c->space, c->sym, c->k, c->a, c->b);
            now = saved;
            if (d && d->value == c->value)
                now->cell[m++] = *c;
        }
        now->cells = m;
    }
}

/* A block that only compares may be decided by where control came from. */
static void thread_jumps(struct block* b)
{
    struct state saved;
    struct block** edge[2];
    int n = 0;
    int i;

    if (b->term == TERM_JMP || b->term == TERM_CMP)
        edge[n++] = &b->t;
    if (b->term == TERM_CMP)
        edge[n++] = &b->f;
    for (i = 0; i < n; i++)
    {
        struct block* next = *edge[i];
        int value;

        if (next->count || next->term != TERM_CMP || next == b)
            continue;
        saved = *now;
        learn_from_edge(now, b, next);
        value = decide(next);
        *now = saved;
        if (value >= 0)
        {
            next->visited = true; /* its other users change too */
            *edge[i] = value ? next->t : next->f;
            changed = true;
        }
    }
}

static void propagate(void)
{
    struct state* states = calloc(order.count + 1, sizeof(*states));
    int i, j;

    if (!states)
        fatal("out of memory");
    reset_values();
    clock_ = 0;
    for (i = 0; i < order.count; i++)
        order.item[i]->endstate = NULL;

    for (i = 0; i < order.count; i++)
    {
        struct block* b = order.item[i];

        now = &states[i];
        start_state(b);
        for (j = 0; j < b->count; j++)
            visit_insn(b, j);
        if (b->term == TERM_CMP)
            visit_compare(b);
        else if (b->term == TERM_IJMP && !code->lowered)
            best_pair(&b->a[0], &b->a[1]);
        b->endstate = now;
    }

    /* The flow graph changes only now, when all states have been used. */
    for (i = 0; i < order.count; i++)
    {
        now = order.item[i]->endstate;
        thread_jumps(order.item[i]);
    }
    for (i = 0; i < order.count; i++)
        order.item[i]->endstate = NULL;
    free(states);
}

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

/* Called for a store while the values are known. */
static void note_slot_store(int k, int value)
{
    int index = slot_index(code, k);
    int home = HOME_NONE;
    int i;

    if (!slot_home || index < 0)
        return;
    for (i = 0; i < now->cells; i++)
    {
        struct cell* c = &now->cell[i];

        if (c->space == SPACE_FRAME && c->value == value && c->k >= 4
            && c->k != k && slot_index(code, c->k) >= 0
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
    for (i = 0; i < code->blocks.count; i++)
        for (j = 0; j < code->blocks.item[i]->count; j++)
        {
            struct insn* insn = &code->blocks.item[i]->code[j];
            int m;

            if (insn->op == OP_STF && insn->k >= 4)
                for (m = 0; m < slot_count; m++)
                    if (slot_home[m] == insn->k)
                        slot_home[m] = HOME_NONE;
        }
    for (i = 0; i < code->blocks.count; i++)
        for (j = 0; j < code->blocks.item[i]->count; j++)
        {
            struct insn* insn = &code->blocks.item[i]->code[j];
            int index;

            if (insn->op != OP_LDF)
                continue;
            index = slot_index(code, insn->k);
            if (index >= 0 && insn->k < 0 && slot_home[index] < HOME_NONE)
            {
                insn->k = slot_home[index];
                changed = true;
            }
        }
}

/* ------------------------------------------------------------------ */
/* Moves at the start of a block                                       */
/* ------------------------------------------------------------------ */

/* A block that several others jump to, such as the exit with the result, may
 * begin with moves.  In the blocks before it they can often be merged with
 * the instructions that make the values.  Those that cannot are found to be
 * equal and shared again later. */
static void hoist_moves(void)
{
    int i, j, m;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];
        int count = 0;

        if (b == code->entry || b->pinned || b->prevs.count < 2)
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
        changed = true;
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
            /* One half begins while the other is in use. */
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
                        && (avr_term_uses(code, b) & R(y[m])))))
                ok = false;
        if (ok && b->term == TERM_CMP)
        {
            for (m = 0; m < count; m++)
                if (active[m] && (avr_term_uses(code, b) & R(x[m])))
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

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
            if (b->code[j].op == OP_MOV && coalesce_at(b, j))
            {
                changed = true;
                block_liveness(code, b);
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
    tracef('Q', "Q: %s %s\n", code->name, when);
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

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

    code = c;
    for (round = 0; round < 20; round++)
    {
        changed = false;
        avr_flow(code);
        avr_liveness(code);
        dump("before propagate");
        if (!code->lowered)
        {
            int i;

            slot_home = malloc((slot_count + 1) * sizeof(*slot_home));
            for (i = 0; i < slot_count; i++)
                slot_home[i] = HOME_UNSEEN;
        }
        propagate();
        if (slot_home)
        {
            use_parameter_homes();
            free(slot_home);
            slot_home = NULL;
        }
        dump("after propagate");
        avr_flow(code);
        avr_liveness(code);
        if (round == 1 && !code->lowered)
        {
            hoist_moves();
            avr_liveness(code);
        }
        coalesce();
        avr_liveness(code);
        if (!changed)
            break;
    }
}

/* ------------------------------------------------------------------ */
/* Sharing frame bytes                                                 */
/* ------------------------------------------------------------------ */

/* The slot that the register stored at i was loaded from, if it still has
 * that value. */
static int copied_slot(struct block* b, int i)
{
    int r = b->code[i].s;
    int j, m;

    for (j = i - 1; j >= 0; j--)
    {
        regset_t uses, defs;

        avr_effects(&b->code[j], &uses, &defs);
        if (!(defs & R(r)))
            continue;
        if (b->code[j].op != OP_LDF)
            return -1;
        for (m = j + 1; m < i; m++)
            if (b->code[m].op == OP_STF && b->code[m].k == b->code[j].k)
                return -1;
        return slot_index(code, b->code[j].k);
    }
    return -1;
}

/* ------------------------------------------------------------------ */
/* Frame bytes that fit in registers                                   */
/* ------------------------------------------------------------------ */

/* Keep a private frame byte in a register instead, if there is one that has no
 * other use as long as the byte is needed.  The byte variables of a program are
 * not register variables to mcg, and it may have spilled more than it had to.
 *
 * A byte that is needed across a call can only have one of SAVED_REGS, which
 * the procedure has to save.  `price' says how many loads and stores a byte
 * must save to be worth that; 0 is for never.  Returns whether it took one.
 *
 * The moves that replace loads and stores are for avr_simplify to remove.  Not
 * with setjmp: see avr_share_slots. */
bool avr_use_registers(struct code* c, int price)
{
    const regset_t usable = 0x0fff0000 | (price ? SAVED_REGS : 0);
    regset_t taken = 0; /* of SAVED_REGS */
    uint8_t* live;
    uint8_t* conflict; /* n by n */
    regset_t* busy;    /* registers that the byte cannot have */
    int (*wish)[32];   /* moves that go if it gets this one */
    int* uses;
    int* reg;
    struct block* first = NULL;
    bool found = false;
    int n;
    int i, j, m;

    code = c;
    if (code->uses_fp || code->saves)
        return false;
    for (i = 0; i < code->blocks.count; i++)
        if (code->blocks.item[i]->pinned)
            return false;
    if (price)
        for (i = 0; i < code->blocks.count; i++)
            for (j = 0; j < code->blocks.item[i]->count; j++)
            {
                regset_t u, d;

                avr_effects(&code->blocks.item[i]->code[j], &u, &d);
                taken |= (u | d) & SAVED_REGS;
            }
    avr_liveness(code);
    n = slot_count;
    if (!n || n > 2000)
        return false;
    live = calloc(n, 1);
    conflict = calloc((size_t)n * n, 1);
    busy = calloc(n, sizeof(*busy));
    wish = calloc(n, sizeof(*wish));
    uses = calloc(n, sizeof(*uses));
    reg = calloc(n, sizeof(*reg));
    if (!live || !conflict || !busy || !wish || !uses || !reg)
        fatal("out of memory");

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];
        regset_t after = b->liveout | avr_term_uses(code, b);

        memcpy(live, b->slotout, n);
        for (m = 0; m < n; m++)
            if (live[m])
                busy[m] |= after;
        for (j = b->count - 1; j >= 0; j--)
        {
            struct insn* insn = &b->code[j];
            int slot = -1;
            regset_t u, d;

            avr_effects(insn, &u, &d);
            if (insn->op == OP_STF || insn->op == OP_LDF)
                slot = slot_index(code, insn->k);
            for (m = 0; m < n; m++)
                if (live[m])
                    busy[m] |= d;
            if (slot >= 0 && insn->op == OP_STF)
            {
                busy[slot] |= after;
                uses[slot]++;
                wish[slot][insn->s]++;
                for (m = 0; m < n; m++)
                    if (live[m] && m != slot)
                        conflict[(size_t)slot * n + m]
                            = conflict[(size_t)m * n + slot] = 1;
                live[slot] = 0;
            }
            after = (after & ~d) | u;
            if (slot >= 0 && insn->op == OP_LDF)
            {
                uses[slot]++;
                wish[slot][insn->d]++;
                live[slot] = 1;
            }
            for (m = 0; m < n; m++)
                if (live[m])
                    busy[m] |= after;
        }
        if (b == code->entry)
            for (j = 0; j < n; j++)
                for (m = 0; live[j] && m < n; m++)
                    if (live[m] && m != j)
                        conflict[(size_t)j * n + m] = 1;
    }
    /* The entry has them all, also if it is the target of a jump. */
    memcpy(live, code->entry->slotin, n);

    for (;;)
    {
        int best = -1, bestreg = 0, bestscore = 0;

        for (i = 0; i < n; i++)
        {
            /* A parameter still has to be loaded, once. */
            int gain = uses[i] - (live[i] && i >= slot_base ? 1 : 0);

            if (reg[i] || gain <= 0)
                continue;
            for (m = 16; m < 44; m++)
            {
                /* r16 to r27 before the ones that have to be saved */
                int r = m < 28 ? m : m - 28;
                int score;
                int other = i + ((r & 1) ? -1 : 1);

                if (!(usable & ~busy[i] & R(r)))
                    continue;
                score = 1 + gain * 4 + wish[i][r] * 8;
                /* Both bytes of an int in one pair. */
                if (other >= 0 && other < n && reg[other] == (r ^ 1))
                    score += 6;
                if (SAVED_REGS & R(r))
                {
                    if (!(taken & R(r)))
                        score -= price * 4;
                    if (score <= 1)
                        continue;
                }
                if (score > bestscore)
                {
                    best = i;
                    bestreg = r;
                    bestscore = score;
                }
            }
        }
        if (best < 0)
            break;
        reg[best] = bestreg;
        if (SAVED_REGS & R(bestreg))
        {
            taken |= R(bestreg);
            found = true;
        }
        for (m = 0; m < n; m++)
            if (conflict[(size_t)best * n + m])
                busy[m] |= R(bestreg);
    }

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];
            int slot;

            if (insn->op != OP_STF && insn->op != OP_LDF)
                continue;
            slot = slot_index(code, insn->k);
            if (slot < 0 || !reg[slot])
                continue;
            if (insn->op == OP_STF)
                insn->d = reg[slot];
            else
                insn->s = reg[slot];
            insn->op = OP_MOV;
            insn->k = 0;
        }
    }
    for (i = n - 1; i >= slot_base; i--)
        if (reg[i] && live[i])
        {
            /* Load a parameter where nothing jumps to. */
            if (!first)
            {
                first = code->entry;
                for (j = 0; j < code->blocks.count; j++)
                {
                    struct block* b = code->blocks.item[j];

                    if ((b->t == code->entry && b->term != TERM_RET)
                        || (b->f == code->entry && b->term == TERM_BR)
                        || (b->f == code->entry && b->term == TERM_CMP))
                        first = NULL;
                }
                if (!first)
                {
                    first = avr_new_block(code);
                    first->term = TERM_JMP;
                    first->t = code->entry;
                    code->entry = first;
                }
            }
            avr_insert(first, 0, OP_LDF, reg[i], 0, i - slot_base);
        }
    free(live);
    free(conflict);
    free(busy);
    free(wish);
    free(uses);
    free(reg);
    return found;
}

/* Every spilled value has bytes of its own, also when one is only a copy of
 * the other or when they are never needed at the same time.  Give such bytes
 * one place.  Only private bytes below the frame base take part.
 *
 * Not in a procedure that calls setjmp: a value may be needed again after a
 * longjmp where the flow graph shows no use of it. */
void avr_share_slots(struct code* c)
{
    uint8_t* live;
    uint8_t* conflict;  /* n by n */
    uint8_t* friend;
    int* place;
    int n;
    int i, j, m, k;

    code = c;
    if (code->uses_fp || code->saves)
        return;
    for (i = 0; i < code->blocks.count; i++)
        if (code->blocks.item[i]->pinned)
            return;
    avr_liveness(code);
    n = slot_count;
    if (!n || n > 2000)
        return;
    live = calloc(n + 1, 1);
    conflict = calloc((size_t)n * n + 1, 1);
    friend = calloc((size_t)n * n + 1, 1);
    place = malloc(n * sizeof(*place));
    if (!live || !conflict || !friend || !place)
        fatal("out of memory");
    #define CONFLICT(a, b) \
        (conflict[(size_t)(a) * n + (b)] = conflict[(size_t)(b) * n + (a)] = 1)

    for (i = 0; i < n; i++)
        place[i] = -1;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        memcpy(live, b->slotout, n);
        for (j = b->count - 1; j >= 0; j--)
        {
            struct insn* insn = &b->code[j];
            int slot, from;

            if (insn->op != OP_STF && insn->op != OP_LDF)
                continue;
            slot = slot_index(code, insn->k);
            if (slot < 0)
                continue;
            place[slot] = slot;
            if (insn->op == OP_LDF)
            {
                live[slot] = 1;
                continue;
            }
            from = copied_slot(b, j);
            if (from >= 0 && from != slot)
                friend[(size_t)slot * n + from] = friend[(size_t)from * n + slot] = 1;
            for (m = 0; m < n; m++)
                if (live[m] && m != slot && m != from)
                    CONFLICT(slot, m);
            live[slot] = 0;
        }
        /* Bytes that may be used without a value: keep them apart. */
        if (b == code->entry)
            for (j = 0; j < n; j++)
                for (m = 0; live[j] && m < n; m++)
                    if (live[m] && m != j)
                        CONFLICT(j, m);
    }

    /* Highest addresses first: they are allocated first and stay. */
    for (i = slot_base - 1; i >= 0; i--)
    {
        int best = -1;
        int pass;

        if (place[i] < 0)
            continue;
        for (pass = 0; pass < 2 && best < 0; pass++)
            for (k = slot_base - 1; k > i && best < 0; k--)
            {
                /* Is k the place of bytes that all get along with i? */
                bool wanted = false;

                if (place[k] != k)
                    continue;
                for (m = i + 1; m < slot_base; m++)
                    if (place[m] == k)
                    {
                        if (conflict[(size_t)i * n + m])
                            break;
                        wanted = wanted || friend[(size_t)i * n + m];
                    }
                if (m == slot_base && (pass == 1 || wanted))
                    best = k;
            }
        if (best >= 0)
            place[i] = best;
    }
    #undef CONFLICT

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];
            int slot;

            if (insn->op != OP_STF && insn->op != OP_LDF)
                continue;
            slot = slot_index(code, insn->k);
            if (slot >= 0 && slot < slot_base)
                insn->k = place[slot] - slot_base;
        }
    }
    free(live);
    free(conflict);
    free(friend);
    free(place);
}

/* ------------------------------------------------------------------ */
/* Variables that are only written                                     */
/* ------------------------------------------------------------------ */

/* A static variable whose address is never taken and that nothing reads needs
 * no stores.  The BASIC front end keeps every address in one such variable. */
bool avr_remove_dead_static(struct code** codes, int count)
{
    ARRAYOF(char) read = { 0 };
    bool found = false;
    int i, j, m, n;

    if (data_has_aliases)
        return false;
    for (i = 0; i < count; i++)
    {
        if (codes[i]->has_volatile)
            return false;
        for (j = 0; j < codes[i]->blocks.count; j++)
        {
            struct block* b = codes[i]->blocks.item[j];

            for (m = 0; m < b->count; m++)
            {
                enum op op = b->code[m].op;

                if (op != OP_LDG && op != OP_LDLO && op != OP_LDHI)
                    continue;
                if (!b->code[m].sym)
                    continue;
                for (n = 0; n < read.count; n++)
                    if (strcmp(read.item[n], b->code[m].sym) == 0)
                        break;
                if (n == read.count)
                    array_append(&read, (char*)b->code[m].sym);
            }
        }
    }

    for (i = 0; i < count; i++)
    {
        bool here = false;

        for (j = 0; j < codes[i]->blocks.count; j++)
        {
            struct block* b = codes[i]->blocks.item[j];

            for (m = 0; m < b->count; m++)
            {
                const char* sym = b->code[m].sym;
                const char* name;

                if (b->code[m].op != OP_STG || !sym || !is_local_symbol(sym))
                    continue;
                name = (sym[0] == '_') ? sym + 1 : sym;
                if (symbol_get(name)->is_exported || data_label_referenced(name))
                    continue;
                for (n = 0; n < read.count; n++)
                    if (strcmp(read.item[n], sym) == 0)
                        break;
                if (n < read.count)
                    continue;
                avr_remove(b, m--);
                here = true;
            }
        }
        if (here)
        {
            found = true;
            avr_simplify(codes[i]);
        }
    }
    return found;
}

/* vim: set sw=4 ts=4 expandtab : */
