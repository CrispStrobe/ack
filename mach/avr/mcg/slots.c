#include "simplify_internal.h"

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
        return avr_s_slot_index(avr_s_code, b->code[j].k);
    }
    return -1;
}

/* ------------------------------------------------------------------ */
/* Frame bytes that fit in registers                                   */
/* ------------------------------------------------------------------ */

/* Keep a private frame byte in a register instead, if there is one that has no
 * other avr_s_use as long as the byte is needed.  The byte variables of a program are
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

    avr_s_code = c;
    if (avr_s_code->uses_fp || avr_s_code->saves)
        return false;
    for (i = 0; i < avr_s_code->blocks.count; i++)
        if (avr_s_code->blocks.item[i]->pinned)
            return false;
    if (price)
        for (i = 0; i < avr_s_code->blocks.count; i++)
            for (j = 0; j < avr_s_code->blocks.item[i]->count; j++)
            {
                regset_t u, d;

                avr_effects(&avr_s_code->blocks.item[i]->code[j], &u, &d);
                taken |= (u | d) & SAVED_REGS;
            }
    avr_liveness(avr_s_code);
    n = avr_s_slot_count;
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

    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];
        regset_t after = b->liveout | avr_term_uses(avr_s_code, b);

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
                slot = avr_s_slot_index(avr_s_code, insn->k);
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
        if (b == avr_s_code->entry)
            for (j = 0; j < n; j++)
                for (m = 0; live[j] && m < n; m++)
                    if (live[m] && m != j)
                        conflict[(size_t)j * n + m] = 1;
    }
    /* The entry has them all, also if it is the target of a jump. */
    memcpy(live, avr_s_code->entry->slotin, n);

    for (;;)
    {
        int best = -1, bestreg = 0, bestscore = 0;

        for (i = 0; i < n; i++)
        {
            /* A parameter still has to be loaded, once. */
            int gain = uses[i] - (live[i] && i >= avr_s_slot_base ? 1 : 0);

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

    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];
            int slot;

            if (insn->op != OP_STF && insn->op != OP_LDF)
                continue;
            slot = avr_s_slot_index(avr_s_code, insn->k);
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
    for (i = n - 1; i >= avr_s_slot_base; i--)
        if (reg[i] && live[i])
        {
            /* Load a parameter where nothing jumps to. */
            if (!first)
            {
                first = avr_s_code->entry;
                for (j = 0; j < avr_s_code->blocks.count; j++)
                {
                    struct block* b = avr_s_code->blocks.item[j];

                    if ((b->t == avr_s_code->entry && b->term != TERM_RET)
                        || (b->f == avr_s_code->entry && b->term == TERM_BR)
                        || (b->f == avr_s_code->entry && b->term == TERM_CMP))
                        first = NULL;
                }
                if (!first)
                {
                    first = avr_new_block(avr_s_code);
                    first->term = TERM_JMP;
                    first->t = avr_s_code->entry;
                    avr_s_code->entry = first;
                }
            }
            avr_insert(first, 0, OP_LDF, reg[i], 0, i - avr_s_slot_base);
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
 * longjmp where the flow graph shows no avr_s_use of it. */
void avr_share_slots(struct code* c)
{
    uint8_t* live;
    uint8_t* conflict;  /* n by n */
    uint8_t* friend;
    int* place;
    int n;
    int i, j, m, k;

    avr_s_code = c;
    if (avr_s_code->uses_fp || avr_s_code->saves)
        return;
    for (i = 0; i < avr_s_code->blocks.count; i++)
        if (avr_s_code->blocks.item[i]->pinned)
            return;
    avr_liveness(avr_s_code);
    n = avr_s_slot_count;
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
    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];

        memcpy(live, b->slotout, n);
        for (j = b->count - 1; j >= 0; j--)
        {
            struct insn* insn = &b->code[j];
            int slot, from;

            if (insn->op != OP_STF && insn->op != OP_LDF)
                continue;
            slot = avr_s_slot_index(avr_s_code, insn->k);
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
        if (b == avr_s_code->entry)
            for (j = 0; j < n; j++)
                for (m = 0; live[j] && m < n; m++)
                    if (live[m] && m != j)
                        CONFLICT(j, m);
    }

    /* Highest addresses first: they are allocated first and stay. */
    for (i = avr_s_slot_base - 1; i >= 0; i--)
    {
        int best = -1;
        int pass;

        if (place[i] < 0)
            continue;
        for (pass = 0; pass < 2 && best < 0; pass++)
            for (k = avr_s_slot_base - 1; k > i && best < 0; k--)
            {
                /* Is k the place of bytes that all get along with i? */
                bool wanted = false;

                if (place[k] != k)
                    continue;
                for (m = i + 1; m < avr_s_slot_base; m++)
                    if (place[m] == k)
                    {
                        if (conflict[(size_t)i * n + m])
                            break;
                        wanted = wanted || friend[(size_t)i * n + m];
                    }
                if (m == avr_s_slot_base && (pass == 1 || wanted))
                    best = k;
            }
        if (best >= 0)
            place[i] = best;
    }
    #undef CONFLICT

    for (i = 0; i < avr_s_code->blocks.count; i++)
    {
        struct block* b = avr_s_code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];
            int slot;

            if (insn->op != OP_STF && insn->op != OP_LDF)
                continue;
            slot = avr_s_slot_index(avr_s_code, insn->k);
            if (slot >= 0 && slot < avr_s_slot_base)
                insn->k = place[slot] - avr_s_slot_base;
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

                if (b->code[m].op != OP_STG || !sym || !avr_s_is_local_symbol(sym))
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
