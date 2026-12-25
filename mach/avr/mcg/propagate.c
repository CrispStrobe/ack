#include "simplify_internal.h"

/* ------------------------------------------------------------------ */
/* Compares                                                            */
/* ------------------------------------------------------------------ */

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

/* Decide the compare of b with the avr_s_values in `avr_s_now'.  1 is true, 0 is false
 * and -1 unknown. */
static int decide(struct block* b)
{
    uint32_t left = 0;
    int i;

    if (b->term != TERM_CMP)
        return -1;
    for (i = 0; i < b->width; i++)
    {
        int v = avr_s_now->reg[b->a[i]];

        if (!IS_CONST(v))
            return -1;
        left |= (uint32_t)v << (8 * i);
        if (!b->isconst && avr_s_now->reg[b->b[i]] != v)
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
    avr_s_changed = true;
}

/* All bytes but the first are the sign of the first. */
static bool is_extended(const int* r, int width)
{
    int v = avr_s_now->reg[r[0]];
    int i;

    for (i = 1; i < width; i++)
    {
        int high = avr_s_now->reg[r[i]];

        if (IS_CONST(v) ? (high != ((v & 0x80) ? 0xff : 0))
            : (IS_CONST(high) || avr_s_values[high].kind != VAL_SX
                || avr_s_values[high].a != v))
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
        avr_s_use(&b->a[i]);
        if (!b->isconst)
            avr_s_use(&b->b[i]);
    }

    /* Constants go on the right. */
    if (!b->isconst)
    {
        all = true;
        for (i = 0; i < b->width; i++)
            all = all && IS_CONST(avr_s_now->reg[b->a[i]]);
        if (all)
        {
            for (i = 0; i < b->width; i++)
            {
                int r = b->a[i];
                b->a[i] = b->b[i];
                b->b[i] = r;
            }
            b->cc = swapped(b->cc);
            avr_s_changed = true;
        }
        all = same = true;
        for (i = 0; i < b->width; i++)
        {
            all = all && IS_CONST(avr_s_now->reg[b->b[i]]);
            same = same && avr_s_now->reg[b->a[i]] == avr_s_now->reg[b->b[i]];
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
                b->k |= (uint32_t)avr_s_now->reg[b->b[i]] << (8 * i);
            avr_s_changed = true;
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
        avr_s_changed = true;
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
        avr_s_changed = true;
    }

    /* Leave out bytes that are known to be equal. */
    if (b->cc == CC_EQ || b->cc == CC_NE)
    {
        for (i = b->width - 1; i >= 0; i--)
        {
            int left = avr_s_now->reg[b->a[i]];
            int right = b->isconst ? (int)((b->k >> (8 * i)) & 0xff)
                                   : avr_s_now->reg[b->b[i]];

            if (left == right)
            {
                remove_compare_byte(b, i);
                avr_s_changed = true;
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
            int left = avr_s_now->reg[b->a[b->width - 1]];
            int right = b->isconst
                ? (int)((b->k >> (8 * (b->width - 1))) & 0xff)
                : avr_s_now->reg[b->b[b->width - 1]];

            if (left == right)
            {
                remove_compare_byte(b, b->width - 1);
                b->cc = as_unsigned(b->cc);
                avr_s_changed = true;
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
            avr_s_changed = true;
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

    avr_s_now->cells = 0;
    for (i = 0; i < 32; i++)
        avr_s_set_reg(i, avr_s_fresh());
    if (b == avr_s_code->entry || b->pinned || b->prevs.count == 0)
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
            *avr_s_now = other;
            continue;
        }
        for (j = 0; j < 32; j++)
        {
            if (avr_s_now->reg[j] != other.reg[j])
                avr_s_now->reg[j] = avr_s_fresh();
            if (other.stamp[j] > avr_s_now->stamp[j])
                avr_s_now->stamp[j] = other.stamp[j];
        }
        for (j = m = 0; j < avr_s_now->cells; j++)
        {
            struct cell* c = &avr_s_now->cell[j];
            struct state* saved = avr_s_now;
            struct cell* d;

            avr_s_now = &other;
            d = avr_s_find_cell(c->space, c->sym, c->k, c->a, c->b);
            avr_s_now = saved;
            if (d && d->value == c->value)
                avr_s_now->cell[m++] = *c;
        }
        avr_s_now->cells = m;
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
        saved = *avr_s_now;
        learn_from_edge(avr_s_now, b, next);
        value = decide(next);
        *avr_s_now = saved;
        if (value >= 0)
        {
            next->visited = true; /* its other users change too */
            *edge[i] = value ? next->t : next->f;
            avr_s_changed = true;
        }
    }
}

void avr_s_propagate(void)
{
    struct state* states = calloc(avr_s_order.count + 1, sizeof(*states));
    int i, j;

    if (!states)
        fatal("out of memory");
    avr_s_reset_values();
    avr_s_clock = 0;
    for (i = 0; i < avr_s_order.count; i++)
        avr_s_order.item[i]->endstate = NULL;

    for (i = 0; i < avr_s_order.count; i++)
    {
        struct block* b = avr_s_order.item[i];

        avr_s_now = &states[i];
        start_state(b);
        for (j = 0; j < b->count; j++)
            avr_s_visit_insn(b, j);
        if (b->term == TERM_CMP)
            visit_compare(b);
        else if (b->term == TERM_IJMP && !avr_s_code->lowered)
            avr_s_best_pair(&b->a[0], &b->a[1]);
        b->endstate = avr_s_now;
    }

    /* The flow graph changes only avr_s_now, when all states have been used. */
    for (i = 0; i < avr_s_order.count; i++)
    {
        avr_s_now = avr_s_order.item[i]->endstate;
        thread_jumps(avr_s_order.item[i]);
    }
    for (i = 0; i < avr_s_order.count; i++)
        avr_s_order.item[i]->endstate = NULL;
    free(states);
}
