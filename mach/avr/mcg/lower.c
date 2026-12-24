#include "avr.h"

/* Decides how a procedure uses the stack and replaces the pseudo instructions
 * for frame bytes, pointers, stack arguments and compares.
 *
 * With a frame, Y is the hardware stack pointer after the frame is made:
 *
 *      Y+1         arguments of the calls this procedure makes
 *                  saved registers (SAVED_REGS)
 *                  spills and locals
 *      Y+N+1       the caller's Y      (the EM frame base)
 *      Y+N+3       return address
 *      Y+N+5       first parameter
 *
 * so ldd and std reach everything in a frame of up to 58 bytes, and storing an
 * argument is no longer than pushing it but needs no clean-up.  A procedure
 * whose frame base escapes (a static link or gto) keeps Y at the frame base,
 * because the other side of the link expects it there.
 *
 * Without a frame, parameters are read through a copy of SP in Z.  Both ways
 * are tried, and the shorter code wins. */

static struct code* code;
static bool simple_stack; /* all depths are known */

/* ------------------------------------------------------------------ */
/* Stack depth                                                         */
/* ------------------------------------------------------------------ */

#define DEPTH_UNSEEN -1
#define DEPTH_UNKNOWN -2

static bool is_exit(struct block* b)
{
    return b->count == 0 && b->term == TERM_RET;
}

static int depth_after(struct block* b)
{
    int depth = b->depth;
    int i;

    for (i = 0; i < b->count && depth >= 0; i++)
    {
        bool known;

        depth += avr_stack_effect(&b->code[i], &known);
        if (!known || depth < 0)
            depth = DEPTH_UNKNOWN;
    }
    return depth;
}

static void set_depth(struct block* b, int depth, bool* again)
{
    if (b->depth == depth || b->depth == DEPTH_UNKNOWN)
        return;
    b->depth = (b->depth == DEPTH_UNSEEN) ? depth : DEPTH_UNKNOWN;
    *again = true;
}

static void find_depths(void)
{
    bool again = true;
    int i;

    for (i = 0; i < code->blocks.count; i++)
        code->blocks.item[i]->depth = DEPTH_UNSEEN;
    code->entry->depth = 0;
    while (again)
    {
        again = false;
        for (i = 0; i < code->blocks.count; i++)
        {
            struct block* b = code->blocks.item[i];
            int depth;

            if (b->depth == DEPTH_UNSEEN)
                continue;
            depth = depth_after(b);
            if (b->term == TERM_JMP || b->term == TERM_CMP)
                set_depth(b->t, depth, &again);
            if (b->term == TERM_CMP)
                set_depth(b->f, depth, &again);
        }
    }
    simple_stack = !code->uses_sp;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b->depth == DEPTH_UNSEEN)
            b->depth = DEPTH_UNKNOWN;
        if (!is_exit(b) && depth_after(b) < 0)
        {
            tracef('Q', "Q: unknown stack depth in block %d of %s\n", b->id,
                code->name);
            simple_stack = false;
        }
    }
}

/* ------------------------------------------------------------------ */
/* Arguments                                                           */
/* ------------------------------------------------------------------ */

static bool moves_stack(struct insn* insn)
{
    bool known;

    return avr_stack_effect(insn, &known) != 0 || !known;
}

/* Turn the pushes of an outermost call into stores in the frame.  Returns the
 * largest number of argument bytes.
 *
 * This needs the stack pointer to be at Y when the first argument is pushed,
 * and again when the arguments are dropped.  A nested call inside still pushes
 * its own arguments, below Y.  What a group may contain is therefore: pushes,
 * complete nested calls, one or more calls that see all arguments, and the
 * instruction that drops them or the end of the procedure. */
static int convert_arguments(void)
{
    int area = 0;
    int i, j, m;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];
        int* pushes = malloc((b->count + 1) * sizeof(*pushes));
        int depth = b->depth;     /* or unknown */
        int called = 0;           /* depth at the last call */
        bool good = depth == 0;   /* the group is as described above */

        for (j = 0; j <= b->count && depth >= 0; j++)
        {
            struct insn* insn = (j < b->count) ? &b->code[j] : NULL;
            bool known = true;
            int before = depth;

            if (insn)
            {
                int change = avr_stack_effect(insn, &known);

                if (!known)
                    break;
                depth += change;
            }
            else if (b->term == TERM_RET
                || (b->term == TERM_JMP && is_exit(b->t)))
                depth = 0;

            if (depth > before)
            {
                /* The arguments of an earlier call that are still there
                 * would be in the way of the next one's. */
                if (insn->op != OP_PUSH || called)
                    good = false;
                if (good)
                    pushes[before] = j;
            }
            else if (depth == before)
            {
                if (!insn)
                    break;
                /* The helpers of libem take registers, except .bls4. */
                if (insn->op == OP_ICALL
                    || (insn->op == OP_CALL && insn->sym[0] != '.'))
                    called = depth;
                else if (insn->op == OP_GETSP || insn->op == OP_GETSPZ)
                    good = false;
            }
            else
            {
                if (good && depth == 0 && called == before && before <= 58
                    && (!insn || insn->op == OP_ASP))
                {
                    for (m = 0; m < before; m++)
                    {
                        struct insn* push = &b->code[pushes[m]];

                        push->op = OP_STY;
                        push->k = before - m;
                    }
                    if (insn)
                        insn->op = OP_NONE;
                    if (area < before)
                        area = before;
                }
                called = 0;
                if (depth == 0)
                    good = true;
            }
        }
        free(pushes);
    }
    return area;
}

/* ------------------------------------------------------------------ */
/* Frame layout                                                        */
/* ------------------------------------------------------------------ */

static int* slot_map;  /* new frame offset of each byte below the base */
static int slot_bytes;

/* Close the gaps that unused spills and locals leave.  Returns the size. */
static int pack_frame(void)
{
    int total = code->locals + code->spills;
    bool* used = calloc(total + 1, sizeof(*used));
    bool addressed = code->uses_fp;
    int size = 0;
    int i, j;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];

            /* The end of the locals, up to the arguments at 4, is an address
             * in them too. */
            if (insn->op == OP_LEAF && insn->k < 4)
                addressed = true;
            if ((insn->op == OP_LDF || insn->op == OP_STF) && insn->k < 0)
            {
                if (-insn->k > total)
                    fatal("avr: frame offset %d in %s", insn->k, code->name);
                used[-insn->k] = true;
            }
        }
    }
    if (addressed)
        for (i = 1; i <= code->locals; i++)
            used[i] = true;

    free(slot_map);
    slot_map = calloc(total + 1, sizeof(*slot_map));
    slot_bytes = total;
    for (i = 1; i <= total; i++)
        if (used[i])
            slot_map[i] = -++size;
    free(used);
    return size;
}

static regset_t written_registers(void)
{
    regset_t set = 0;
    int i, j;

    for (i = 0; i < code->blocks.count; i++)
        for (j = 0; j < code->blocks.item[i]->count; j++)
        {
            regset_t uses, defs;

            avr_effects(&code->blocks.item[i]->code[j], &uses, &defs);
            set |= defs;
        }
    return set;
}

static void replace_frame_access(struct insn* insn, int y)
{
    if (y >= 0 && y <= 63)
    {
        insn->op = (insn->op == OP_LDF) ? OP_LDY : OP_STY;
        insn->k = y;
    }
    else if (insn->op == OP_LDF)
    {
        insn->op = OP_LDP;
        insn->s = 28;
        insn->s2 = 29;
        insn->k = y;
    }
    else
    {
        insn->op = OP_STP;
        insn->d = 28;
        insn->d2 = 29;
        insn->k = y;
    }
}

static void add_prologue_block(struct block** prologue)
{
    struct block* b = avr_new_block(code);

    b->term = TERM_JMP;
    b->t = code->entry;
    code->entry = b;
    *prologue = b;
}

/* Code that is entered with a frame pointer from elsewhere, by gto, expects it
 * to be the base of the frame.  In all other code Y is the stack pointer. */
static bool needs_base(void)
{
    int i, j;

    if (!code->uses_fp)
        return false;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b->pinned)
            return true;
        for (j = 0; j < b->count; j++)
            if (b->code[j].op == OP_SETFP)
                return true;
    }
    return false;
}

static void make_frame(bool store_arguments)
{
    struct block* prologue;
    bool at_base = needs_base();
    int area = 0;
    int size, base;
    regset_t saved;
    int slot;
    int i, j, r;

    code->framed = true;
    if (store_arguments && !at_base)
        area = convert_arguments();
    size = pack_frame();
    saved = written_registers() & SAVED_REGS;
    if (code->saves)
        saved = SAVED_REGS;
    slot = area + 1;
    for (r = 2; r <= 15; r++)
        if (saved & R(r))
            area++;
    code->framesize = area + size;

    /* A return whose stack depth is not zero has to restore SP from Y. */
    find_depths();
    for (i = 0; i < code->blocks.count; i++)
        if (code->blocks.item[i]->term == TERM_RET)
            code->blocks.item[i]->k = depth_after(code->blocks.item[i]) != 0;

    base = at_base ? 0 : code->framesize + 1;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];
            int k = insn->k;

            if (insn->op == OP_GETFP && !at_base)
            {
                insn->op = OP_LEAF;
                k = 0;
            }
            if (insn->op != OP_LDF && insn->op != OP_STF && insn->op != OP_LEAF)
                continue;
            /* An address below the locals is not that of a spill. */
            if (k < 0 && (insn->op != OP_LEAF || -k <= code->locals))
                k = (-k <= slot_bytes && slot_map[-k]) ? slot_map[-k] : k;
            k += base;
            if (insn->op != OP_LEAF)
            {
                replace_frame_access(insn, k);
                continue;
            }
            {
                int d = insn->d, d2 = insn->d2;

                insn->op = OP_MOV;
                insn->s = 28;
                avr_insert(b, j + 1, OP_MOV, d2, 29, 0);
                if (k)
                {
                    avr_insert(b, j + 2, OP_ADDW, d, 0, k & 0xffff)->d2 = d2;
                    j++;
                }
                j++;
            }
        }
    }

    add_prologue_block(&prologue);
    avr_add(prologue, OP_ENTER, 0, 0, code->framesize);
    if (at_base)
    {
        /* .enter leaves Y at the stack pointer. */
        avr_add_adjust(prologue, 28, 29, code->framesize + 1);
        slot -= code->framesize + 1;
    }
    for (r = 2; r <= 15; r++)
        if (saved & R(r))
        {
            int here = slot++;

            avr_add(prologue, OP_STF, 0, r, 0);
            replace_frame_access(&prologue->code[prologue->count - 1], here);
            for (i = 0; i < code->blocks.count; i++)
            {
                struct block* b = code->blocks.item[i];

                if (b->term != TERM_RET)
                    continue;
                avr_add(b, OP_LDF, r, 0, 0);
                replace_frame_access(&b->code[b->count - 1], here);
            }
        }
    if (at_base)
        for (i = 0; i < code->blocks.count; i++)
            if (code->blocks.item[i]->term == TERM_RET)
                avr_add_adjust(code->blocks.item[i], 28, 29,
                    -(code->framesize + 1) & 0xffff);
}

/* Whether the parameters can be read without a frame pointer. */
static bool frameless_possible(void)
{
    int i, j;

    if (!simple_stack || code->uses_fp)
        return false;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];
        int depth = b->depth;

        if (b->pinned)
            return false;
        for (j = 0; j < b->count; j++)
        {
            struct insn* insn = &b->code[j];
            bool known;

            if (insn->op == OP_LEAF)
                return false;
            if (insn->op == OP_LDF || insn->op == OP_STF)
                /* ldd reaches 63 bytes, and up to 10 registers are saved. */
                if (insn->k < 4 || insn->k + depth > 52)
                    return false;
            depth += avr_stack_effect(insn, &known);
        }
    }
    return true;
}

static struct block* dropping_return(int depth)
{
    struct block* b = avr_new_block(code);

    b->depth = depth;
    b->term = TERM_RET;
    avr_add(b, OP_ASP, 0, 0, depth);
    return b;
}

static void make_frameless(void)
{
    struct block* prologue;
    regset_t saved = written_registers() & SAVED_REGS;
    int i, r;

    code->framed = false;
    if (code->saves)
        saved = SAVED_REGS;
    code->framesize = 0;

    /* Returns are as short as jumps, and each knows its stack depth. */
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b->term == TERM_JMP && is_exit(b->t))
            b->term = TERM_RET;
        if (b->term == TERM_CMP && depth_after(b))
        {
            if (is_exit(b->t))
                b->t = dropping_return(depth_after(b));
            if (is_exit(b->f))
                b->f = dropping_return(depth_after(b));
        }
        if (b->term == TERM_RET && b->depth >= 0)
        {
            int depth = depth_after(b);

            if (depth > 0)
                avr_add(b, OP_ASP, 0, 0, depth);
        }
    }

    if (!saved)
        return;
    add_prologue_block(&prologue);
    prologue->depth = 0;
    for (r = 15; r >= 2; r--)
        if (saved & R(r))
        {
            avr_add(prologue, OP_PUSH, 0, r, 0);
            code->framesize++;
        }
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b == prologue)
            continue;
        if (b->term == TERM_RET)
            for (r = 2; r <= 15; r++)
                if (saved & R(r))
                    avr_add(b, OP_POP, r, 0, 0);
        if (b->depth >= 0)
            b->depth += code->framesize;
    }
}

/* ------------------------------------------------------------------ */
/* Pointers                                                            */
/* ------------------------------------------------------------------ */

/* What Z holds. */
static struct
{
    bool valid;
    bool sp;       /* SP plus `offset' at stack depth 0 */
    int lo, hi;    /* or this pair plus `offset' */
    int offset;
} z;

/* The smallest displacement from the same base in the accesses that follow,
 * if one value of Z can serve them all. */
static int lowest_offset(struct block* b, int i, int lo, int hi, int k)
{
    int low = k, high = k;

    for (i++; i < b->count; i++)
    {
        struct insn* insn = &b->code[i];
        regset_t uses, defs;
        int offset = insn->k;

        avr_effects(insn, &uses, &defs);
        if ((insn->op == OP_LDP && insn->s == lo && insn->s2 == hi)
            || (insn->op == OP_STP && insn->d == lo && insn->d2 == hi))
        {
            int newlow = offset < low ? offset : low;
            int newhigh = offset > high ? offset : high;

            if (newhigh - newlow > 63)
                break;
            low = newlow;
            high = newhigh;
            defs &= ~PAIR(30);
        }
        if (defs & (R(lo) | R(hi) | PAIR(30)))
            break;
    }
    return low;
}

static void lower_pointers(struct block* b)
{
    int depth = b->depth;
    int i;

    z.valid = false;
    for (i = 0; i < b->count; i++)
    {
        struct insn* insn = &b->code[i];
        regset_t uses, defs;
        bool known;

        if (insn->op == OP_LDF || insn->op == OP_STF)
        {
            /* Only a frameless procedure has these left.  The first
             * parameter, frame offset 4, is at SP+3 at depth 0. */
            bool store = insn->op == OP_STF;

            if (!z.valid || !z.sp)
            {
                avr_insert(b, i++, OP_GETSPZ, 0, 0, 0);
                insn = &b->code[i];
                z.valid = z.sp = true;
                z.offset = -depth;
            }
            insn->op = store ? OP_STZ : OP_LDZ;
            insn->k = insn->k - 1 - z.offset;
        }
        else if (insn->op == OP_LDP || insn->op == OP_STP)
        {
            bool store = insn->op == OP_STP;
            int lo = store ? insn->d : insn->s;
            int hi = store ? insn->d2 : insn->s2;

            if (!z.valid || z.sp || z.lo != lo || z.hi != hi
                || insn->k < z.offset || insn->k > z.offset + 63)
            {
                int offset = 0;
                int low = lowest_offset(b, i, lo, hi, insn->k);

                if (low < 0 || insn->k > 63)
                    offset = low;
                avr_insert(b, i++, OP_MOV, 30, lo, 0);
                avr_insert(b, i++, OP_MOV, 31, hi, 0);
                if (offset)
                    avr_insert(b, i++, OP_ADDW, 30, 0, offset & 0xffff)->d2 = 31;
                insn = &b->code[i];
                z.valid = true;
                z.sp = false;
                z.lo = lo;
                z.hi = hi;
                z.offset = offset;
            }
            insn->op = store ? OP_STZ : OP_LDZ;
            insn->k -= z.offset;
        }
        else if (insn->op == OP_ICALL)
        {
            int lo = insn->s, hi = insn->s2;

            avr_insert(b, i++, OP_MOV, 30, lo, 0);
            avr_insert(b, i++, OP_MOV, 31, hi, 0);
            avr_insert(b, i++, OP_LSR, 31, 0, 0);
            avr_insert(b, i++, OP_ROR, 30, 0, 0);
            insn = &b->code[i];
            insn->s = 30;
            insn->s2 = 31;
        }

        avr_effects(insn, &uses, &defs);
        if (z.valid && ((defs & PAIR(30))
                || (!z.sp && (defs & (R(z.lo) | R(z.hi))))))
            z.valid = false;
        depth += avr_stack_effect(insn, &known);
    }
    if (b->term == TERM_IJMP)
    {
        avr_add(b, OP_MOV, 30, b->a[0], 0);
        avr_add(b, OP_MOV, 31, b->a[1], 0);
        avr_add(b, OP_LSR, 31, 0, 0);
        avr_add(b, OP_ROR, 30, 0, 0);
        b->a[0] = 30;
        b->a[1] = 31;
    }
}

/* ------------------------------------------------------------------ */
/* Compares                                                            */
/* ------------------------------------------------------------------ */

/* A register for a compare in b.  If all are in use, one that the compare does
 * not need is saved on the stack, and *borrowed is set to it: neither push nor
 * pop changes the flags. */
static int free_register(struct block* b, regset_t live, bool high, int* borrowed)
{
    static const int choice[] = { 30, 31, 0, 24, 25, 26, 27, 22, 23,
        20, 21, 18, 19, 16, 17 };
    int count = sizeof(choice) / sizeof(*choice);
    int i, j;

    for (i = 0; i < count; i++)
        if (!(live & R(choice[i])) && (!high || choice[i] >= 16))
            return choice[i];
    for (i = 0; i < count; i++)
    {
        if (choice[i] < 16)
            continue;
        for (j = 0; j < b->width && b->a[j] != choice[i]; j++)
            ;
        if (j == b->width)
            break;
    }
    *borrowed = choice[i];
    avr_add(b, OP_PUSH, 0, *borrowed, 0);
    return *borrowed;
}

static bool one_bit(int k, int* bit)
{
    int i;

    for (i = 0; i < 8; i++)
        if (k == (1 << i))
        {
            *bit = i;
            return true;
        }
    return false;
}

/* [mov x,y] andi x,1<<n and a branch on x, with no other use of x: test the
 * bit of y.  Returns false if the block does not end like that. */
static bool lower_bit_test(struct block* b)
{
    int x = b->a[0];
    int at = -1, copy = -1;
    int i, bit;

    for (i = b->count - 1; i >= 0; i--)
    {
        struct insn* insn = &b->code[i];
        regset_t uses, defs;

        avr_effects(insn, &uses, &defs);
        if (at < 0)
        {
            if ((uses | defs) & R(x))
            {
                if (insn->op != OP_ANDI || !one_bit(insn->k, &bit))
                    return false;
                at = i;
            }
        }
        else if ((uses | defs) & R(x))
        {
            if (insn->op == OP_MOV && insn->d == x)
                copy = i;
            break;
        }
    }
    if (at < 0)
        return false;
    if (copy >= 0)
    {
        int y = b->code[copy].s;

        for (i = copy + 1; i < b->count; i++)
        {
            regset_t uses, defs;

            avr_effects(&b->code[i], &uses, &defs);
            if (defs & R(y))
                break;
        }
        if (i == b->count)
            b->a[0] = y;
        else
            copy = -1;
    }
    avr_remove(b, at);
    if (copy >= 0)
        avr_remove(b, copy);
    b->term = TERM_BR;
    b->cc = (b->cc == CC_EQ) ? CC_BC : CC_BS;
    b->k = bit;
    return true;
}

static void lower_compare(struct block* b)
{
    regset_t after = b->liveout;
    regset_t live = after | avr_term_uses(code, b);
    int w = b->width;
    int* a = b->a;
    bool equality = b->cc == CC_EQ || b->cc == CC_NE;
    bool dead[4];
    int i, t = -1, held = -1;
    int borrowed = -1;

    #define KBYTE(n) ((int)((b->k >> (8 * (n))) & 0xff))

    for (i = 0; i < w; i++)
    {
        int j;

        dead[i] = !(after & R(a[i]));
        for (j = 0; j < w; j++)
            if (j != i && a[j] == a[i])
                dead[i] = false;
    }
    if (b->isconst && w == 1 && b->k == 0 && equality && dead[0]
        && lower_bit_test(b))
        return;
    b->term = TERM_BR;

    if (!b->isconst)
    {
        for (i = 0; i < w; i++)
            avr_add(b, i ? OP_CPC : OP_CP, a[i], b->b[i], 0);
        return;
    }

    /* The sign alone. */
    if (b->k == 0 && (b->cc == CC_LT || b->cc == CC_GE))
    {
        avr_add(b, OP_TST, a[w - 1], 0, 0);
        b->cc = (b->cc == CC_LT) ? CC_MI : CC_PL;
        return;
    }

    /* Low bytes of zero do not matter to an order. */
    if (!equality)
        while (w > 1 && KBYTE(0) == 0)
        {
            for (i = 0; i + 1 < w; i++)
            {
                a[i] = a[i + 1];
                dead[i] = dead[i + 1];
            }
            b->k >>= 8;
            w--;
        }

    if (w == 1)
    {
        if (b->k == 0 && equality)
            avr_add(b, OP_TST, a[0], 0, 0);
        else if (a[0] >= 16)
            avr_add(b, OP_CPI, a[0], 0, KBYTE(0));
        else
        {
            t = borrowed >= 0 ? borrowed : free_register(b, live, true, &borrowed);
            avr_add(b, OP_LDI, t, 0, KBYTE(0));
            avr_add(b, OP_CP, a[0], t, 0);
            if (borrowed >= 0)
                avr_add(b, OP_POP, borrowed, 0, 0);
        }
        return;
    }

    /* adiw and sbiw set the flags of a 16-bit subtraction. */
    if (w == 2 && a[0] >= 24 && !(a[0] & 1) && a[1] == a[0] + 1)
    {
        if (b->k == 0 || (dead[0] && dead[1] && b->k <= 63))
        {
            avr_add(b, OP_ADIW, a[0], 0, -(int)b->k)->d2 = a[1];
            return;
        }
        if (equality && dead[0] && dead[1] && b->k >= 0x10000 - 63)
        {
            avr_add(b, OP_ADIW, a[0], 0, 0x10000 - (int)b->k)->d2 = a[1];
            return;
        }
    }

    if (b->k == 0)
    {
        /* EQ or NE: any bit set. */
        for (i = 0; i < w; i++)
            if (dead[i])
                break;
        if (i < w)
            t = a[i];
        else
        {
            i = 0;
            t = free_register(b, live, false, &borrowed);
            avr_add(b, OP_MOV, t, a[0], 0);
        }
        {
            int j;

            for (j = 0; j < w; j++)
                if (j != i)
                    avr_add(b, OP_OR, t, a[j], 0);
        }
        if (borrowed >= 0)
            avr_add(b, OP_POP, borrowed, 0, 0);
        return;
    }

    for (i = 0; i < w; i++)
    {
        int k = KBYTE(i);

        if (a[i] >= 16 && i == 0)
        {
            avr_add(b, OP_CPI, a[0], 0, k);
            continue;
        }
        if (a[i] >= 16 && dead[i])
        {
            avr_add(b, OP_SBCI, a[i], 0, k);
            continue;
        }
        if (held != k)
        {
            t = borrowed >= 0 ? borrowed : free_register(b, live, true, &borrowed);
            avr_add(b, OP_LDI, t, 0, k);
            held = k;
        }
        avr_add(b, i ? OP_CPC : OP_CP, a[i], t, 0);
    }
    if (borrowed >= 0)
        avr_add(b, OP_POP, borrowed, 0, 0);
    #undef KBYTE
}

/* ------------------------------------------------------------------ */
/* Last improvements                                                   */
/* ------------------------------------------------------------------ */

static bool is_pair_move(struct insn* a, struct insn* b)
{
    return a->op == OP_MOV && b->op == OP_MOV && (a->d ^ 1) == b->d
        && (a->s ^ 1) == b->s && (a->d & 1) == (a->s & 1);
}

/* Bring the two halves of a pair move together. */
static void pair_moves(struct block* b)
{
    int i, j, m;

    for (i = 0; i < b->count; i++)
    {
        if (b->code[i].op != OP_MOV)
            continue;
        for (j = i + 1; j < b->count && j < i + 12; j++)
        {
            struct insn move = b->code[j];
            regset_t uses, defs;

            if (is_pair_move(&b->code[i], &move))
            {
                /* Can move j to just after i, or i to just before j? */
                bool up = true, down = true;

                for (m = i + 1; m < j; m++)
                {
                    avr_effects(&b->code[m], &uses, &defs);
                    if ((defs & (R(move.s) | R(move.d))) || (uses & R(move.d)))
                        up = false;
                    if ((defs & (R(b->code[i].s) | R(b->code[i].d)))
                        || (uses & R(b->code[i].d)))
                        down = false;
                }
                if (b->code[i].d == move.s || b->code[i].s == move.d)
                    up = down = false;
                if (!up && !down)
                    break;
                if (up)
                {
                    b->code[i].op = OP_MOVW;
                    b->code[i].d &= ~1;
                    b->code[i].s &= ~1;
                    avr_remove(b, j);
                }
                else
                {
                    b->code[j].op = OP_MOVW;
                    b->code[j].d &= ~1;
                    b->code[j].s &= ~1;
                    avr_remove(b, i--);
                }
                break;
            }
        }
    }
}

/* A constant pair that another pair already holds is one movw. */
static void copy_constants(struct block* b)
{
    int value[32];
    int i, r;

    for (r = 0; r < 32; r++)
        value[r] = -1;
    for (i = 0; i < b->count; i++)
    {
        struct insn* insn = &b->code[i];
        regset_t uses, defs;

        if (insn->op == OP_LDI && i + 1 < b->count
            && insn[1].op == OP_LDI && (insn->d ^ 1) == insn[1].d)
        {
            int lo = (insn->d & 1) ? insn[1].k : insn->k;
            int hi = (insn->d & 1) ? insn->k : insn[1].k;

            for (r = 0; r < 32; r += 2)
                if (value[r] == lo && value[r + 1] == hi && r != (insn->d & ~1))
                {
                    insn->op = OP_MOVW;
                    insn->d &= ~1;
                    insn->s = r;
                    avr_remove(b, i + 1);
                    insn = &b->code[i];
                    value[insn->d] = lo;
                    value[insn->d + 1] = hi;
                    break;
                }
            if (r < 32)
                continue;
        }
        avr_effects(insn, &uses, &defs);
        for (r = 0; r < 32; r++)
            if (defs & R(r))
                value[r] = -1;
        if (insn->op == OP_LDI)
            value[insn->d] = insn->k;
    }
}

/* lds r,port; ori r,bit; sts port,r is one instruction for the low I/O
 * registers, as avr-gcc also has it. */
static void set_bits(struct block* b)
{
    int i, bit;

    for (i = 0; i + 2 < b->count; i++)
    {
        struct insn* in = &b->code[i];

        if (in[0].op != OP_LDG || in[0].sym || in[0].k < 0x20 || in[0].k >= 0x40
            || in[2].op != OP_STG || in[2].sym || in[2].k != in[0].k
            || in[1].d != in[0].d || in[2].s != in[0].d
            || (in[2].live & R(in[0].d)))
            continue;
        if (in[1].op == OP_ORI && one_bit(in[1].k, &bit))
            in[0].op = OP_SBI;
        else if (in[1].op == OP_ANDI && one_bit(~in[1].k & 0xff, &bit))
            in[0].op = OP_CBI;
        else
            continue;
        in[0].k -= 0x20;
        in[0].d = bit;
        avr_remove(b, i + 1);
        avr_remove(b, i + 1);
    }
}

/* A call that ends a procedure without a frame is a jump. */
static void tail_calls(void)
{
    int i;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b->term == TERM_RET && b->count
            && b->code[b->count - 1].op == OP_CALL
            && !moves_stack(&b->code[b->count - 1]))
        {
            b->term = TERM_JSYM;
            b->sym = b->code[b->count - 1].sym;
            b->count--;
        }
    }
}

static bool sets_result_flags(enum op op)
{
    switch (op)
    {
        case OP_ADD: case OP_ADC: case OP_SUB: case OP_SUBI:
        case OP_AND: case OP_ANDI: case OP_OR: case OP_ORI: case OP_EOR:
        case OP_COM: case OP_NEG: case OP_INC: case OP_DEC:
        case OP_LSL: case OP_ROL: case OP_LSR: case OP_ROR: case OP_ASR:
            return true;

        default:
            return false;
    }
}

/* tst is not needed right after an instruction with the same result.  Only
 * moves, loads and stores may be in between. */
static void drop_tests(struct block* b)
{
    int last = b->count - 1;
    int i, r;

    if (b->term != TERM_BR || last < 1 || b->code[last].op != OP_TST
        || (b->cc != CC_EQ && b->cc != CC_NE && b->cc != CC_MI && b->cc != CC_PL))
        return;
    r = b->code[last].d;
    for (i = last - 1; i >= 0; i--)
    {
        struct insn* insn = &b->code[i];
        regset_t uses, defs;

        avr_effects(insn, &uses, &defs);
        if (sets_result_flags(insn->op) && insn->d == r)
        {
            avr_remove(b, last);
            return;
        }
        if (defs & (R(r) | FLAGS))
            return;
    }
}

static struct code* finish(struct code* c)
{
    int i;

    code = c;
    code->lowered = true;
    for (i = 0; i < code->blocks.count; i++)
        lower_pointers(code->blocks.item[i]);
    avr_liveness(code);
    for (i = 0; i < code->blocks.count; i++)
        if (code->blocks.item[i]->term == TERM_CMP)
            lower_compare(code->blocks.item[i]);
    avr_simplify(code);
    for (i = 0; i < code->blocks.count; i++)
    {
        set_bits(code->blocks.item[i]);
        copy_constants(code->blocks.item[i]);
        pair_moves(code->blocks.item[i]);
        drop_tests(code->blocks.item[i]);
    }
    if (!code->framed)
        tail_calls();
    avr_merge_tails(code);
    avr_layout(code);
    return code;
}

/* The size, with something added for pushes and pops: sequences with stores
 * can still be shared. */
static int cost_of(struct code* c)
{
    int cost = c->size * 4;
    int i, j;

    for (i = 0; i < c->blocks.count; i++)
    {
        struct block* b = c->blocks.item[i];

        for (j = 0; j < b->count; j++)
            if (b->code[j].op == OP_PUSH || b->code[j].op == OP_POP
                || b->code[j].op == OP_ASP)
                cost += 2 * avr_insn_size(c, &b->code[j]);
    }
    return cost;
}

struct code* avr_lower(struct code* original)
{
    struct code* best = NULL;
    int way;

    for (way = 0; way < 3; way++)
    {
        code = original;
        avr_find_prevs(code);
        find_depths();
        if (way == 0 && !frameless_possible())
            continue;
        code = avr_copy(original);
        if (way == 0)
            make_frameless();
        else
            make_frame(way == 1);
        finish(code);
        code->cost = cost_of(code);
        if (!best || code->cost < best->cost)
            best = code;
    }
    return best;
}

/* vim: set sw=4 ts=4 expandtab : */
