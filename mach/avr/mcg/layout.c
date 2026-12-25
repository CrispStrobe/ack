#include "avr.h"

/* Merges equal block endings, orders blocks, chooses the shortest branches
 * and prints the result.  All distances inside a module are known here, so the
 * assembler needs no relaxation. */

/* ------------------------------------------------------------------ */
/* Sizes                                                               */
/* ------------------------------------------------------------------ */

static bool is_io(const struct insn* insn)
{
    return !insn->sym && insn->k >= 0x20 && insn->k <= 0x5f;
}

/* The value of a 16-bit adjustment as a signed number. */
static int adjustment(const struct insn* insn)
{
    return (int16_t)insn->k;
}

static bool is_adiw(const struct insn* insn)
{
    int k = adjustment(insn);

    return insn->d >= 24 && !(insn->d & 1) && insn->d2 == insn->d + 1
        && k >= -63 && k <= 63;
}

static bool only_low(const struct insn* insn)
{
    return !(insn->live & R(insn->d2));
}

static int adjust_size(const struct insn* insn)
{
    if (is_adiw(insn) || only_low(insn) || (insn->k & 0xff) == 0)
        return 2;
    return 4;
}

#define MAXPOPS 9

int avr_insn_size(struct code* code, const struct insn* insn)
{
    int n;

    switch (insn->op)
    {
        case OP_NONE:
            return 0;

        case OP_LDG:
        case OP_STG:
            return is_io(insn) ? 2 : 4;

        case OP_CALL:
            return insn->d ? 4 : 2; /* see place_all */

        case OP_ASP:
            n = insn->k < 0 ? -insn->k : insn->k;
            return n <= MAXPOPS ? 2 * n : 18;

        case OP_GETSPZ:
            return 4;

        case OP_GETSP:
            return 8;

        case OP_SETSP:
            return 14;

        case OP_ADDSP:
        case OP_SUBSP:
            return 18;

        case OP_GETFP:
        case OP_SETFP:
            return 2;

        case OP_ENTER:
            return insn->k == 0 ? 4 : insn->k <= 255 ? 6 : 8;

        case OP_ADDW:
            return adjust_size(insn);

        case OP_SX:
            return insn->d == insn->s ? 4 : 6;

        default:
            return 2;
    }
}

static int leave_size(struct code* code, struct block* b)
{
    if (!code->framed)
        return 2;
    if (code->framesize == 0 && !b->k)
        return 6;
    return code->framesize <= 255 ? 6 : 8;
}

static int code_size(struct code* code, struct block* b)
{
    int size = 0;
    int i;

    for (i = 0; i < b->count; i++)
        size += avr_insn_size(code, &b->code[i]);
    return size;
}

/* ------------------------------------------------------------------ */
/* Tail merging                                                        */
/* ------------------------------------------------------------------ */

bool avr_same_insn(const struct insn* a, const struct insn* b)
{
    if (a->op != b->op || a->d != b->d || a->d2 != b->d2 || a->s != b->s
        || a->s2 != b->s2 || a->k != b->k)
        return false;
    if (a->op == OP_ADDW && only_low(a) != only_low(b))
        return false;
    if (!a->sym || !b->sym)
        return a->sym == b->sym;
    return strcmp(a->sym, b->sym) == 0;
}

static bool is_bit_test(const struct block* b)
{
    return b->cc == CC_BS || b->cc == CC_BC;
}

static bool same_term(struct block* a, struct block* b)
{
    if (a->term != b->term)
        return false;
    switch (a->term)
    {
        case TERM_JMP:
            return a->t == b->t;

        case TERM_BR:
            return a->t == b->t && a->f == b->f && a->cc == b->cc
                && (!is_bit_test(a) || (a->a[0] == b->a[0] && a->k == b->k));

        case TERM_RET:
            return a->k == b->k;

        case TERM_JSYM:
            return strcmp(a->sym, b->sym) == 0;

        case TERM_IJMP:
            return true;

        default:
            return false;
    }
}

static int common_tail(struct block* a, struct block* b)
{
    int n = 0;

    while (n < a->count && n < b->count
        && avr_same_insn(&a->code[a->count - 1 - n], &b->code[b->count - 1 - n]))
        n++;
    return n;
}

/* The bytes that merging the ends of two blocks saves. */
static int merge_gain(struct code* code, struct block* a, struct block* b,
    int* count)
{
    int gain = 0;
    int i;

    if (!same_term(a, b))
        return 0;
    *count = common_tail(a, b);
    for (i = 0; i < *count; i++)
        gain += avr_insn_size(code, &a->code[a->count - 1 - i]);
    if (a->term == TERM_RET)
        gain += leave_size(code, a) - 2;
    else if (a->term == TERM_JSYM || a->term == TERM_BR)
        gain += 2;
    if ((*count == a->count && !a->pinned && a != code->entry)
        || (*count == b->count && !b->pinned && b != code->entry))
        gain += 2;
    return gain;
}

static void try_twin(struct code* code, struct block* a, struct block* b)
{
    int count = 0;
    int gain = merge_gain(code, a, b, &count);

    if (gain > a->twin_gain
        || (a->twin && gain == a->twin_gain && b->order < a->twin->order))
    {
        a->twin = b;
        a->twin_gain = gain;
        a->twin_count = count;
    }
}

/* Find the best later block to merge each block with.  Only the pairs with a
 * block that has changed are compared again, because a large switch has very
 * many pairs. */
static void find_twins(struct code* code)
{
    ARRAYOF(struct block) changed = { 0 };
    int i, j;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        b->order = i;
        if (b->changed)
            array_append(&changed, b);
    }
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* a = code->blocks.item[i];

        if (a->changed || (a->twin && (a->twin->changed || !a->twin->visited)))
        {
            a->twin = NULL;
            a->twin_gain = 2;
            for (j = i + 1; j < code->blocks.count; j++)
                try_twin(code, a, code->blocks.item[j]);
        }
        else
            for (j = 0; j < changed.count; j++)
                if (changed.item[j]->order > i)
                    try_twin(code, a, changed.item[j]);
    }
    for (i = 0; i < changed.count; i++)
        changed.item[i]->changed = false;
    free(changed.item);
}

static void redirect(struct code* code, struct block* from, struct block* to)
{
    int i;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b->t == from || b->f == from)
            b->changed = true;
        if (b->t == from)
            b->t = to;
        if (b->f == from)
            b->f = to;
    }
}

void avr_merge_tails(struct code* code)
{
    int i;

    avr_find_prevs(code);
    for (i = 0; i < code->blocks.count; i++)
        code->blocks.item[i]->changed = true;
    for (;;)
    {
        struct block* besta = NULL;
        struct block* bestb;
        int bestcount;

        find_twins(code);
        for (i = 0; i < code->blocks.count; i++)
        {
            struct block* a = code->blocks.item[i];

            if (a->twin && (!besta || a->twin_gain > besta->twin_gain))
                besta = a;
        }
        if (!besta)
            break;
        bestb = besta->twin;
        bestcount = besta->twin_count;

        /* Make one of them the common tail, or split it off. */
        if (bestcount == bestb->count && !bestb->pinned && bestb != code->entry)
        {
            struct block* swap = besta;
            besta = bestb;
            bestb = swap;
        }
        if (bestcount == besta->count && !besta->pinned && besta != code->entry)
        {
            if (bestcount == bestb->count)
            {
                redirect(code, besta, bestb);
                besta->term = TERM_RET;
                avr_find_prevs(code);
                continue;
            }
            bestb->count -= bestcount;
            bestb->term = TERM_JMP;
            bestb->t = besta;
            bestb->changed = true;
            bestb->f = NULL;
            avr_find_prevs(code);
            continue;
        }
        {
            struct block* tail = avr_new_block(code);

            tail->term = besta->term;
            tail->cc = besta->cc;
            tail->k = besta->k;
            tail->t = besta->t;
            tail->f = besta->f;
            tail->sym = besta->sym;
            memcpy(tail->a, besta->a, sizeof(tail->a));
            for (i = besta->count - bestcount; i < besta->count; i++)
            {
                struct insn insn = besta->code[i];

                *avr_add(tail, OP_NONE, 0, 0, 0) = insn;
            }
            besta->count -= bestcount;
            bestb->count -= bestcount;
            besta->term = bestb->term = TERM_JMP;
            besta->t = bestb->t = tail;
            besta->f = bestb->f = NULL;
            besta->changed = bestb->changed = tail->changed = true;
            avr_find_prevs(code);
        }
    }
    avr_flow(code);
}

/* ------------------------------------------------------------------ */
/* Block order                                                         */
/* ------------------------------------------------------------------ */

/* Place blocks so that as many as possible fall into their successor. */
static void order_blocks(struct code* code, int strategy)
{
    ARRAYOF(struct block) out = { 0 };
    int i;

    for (i = 0; i < code->blocks.count; i++)
        code->blocks.item[i]->placed = false;
    for (i = -1; i < code->blocks.count; i++)
    {
        struct block* b = (i < 0) ? code->entry : code->blocks.item[i];

        while (b && !b->placed)
        {
            struct block* next = NULL;

            b->placed = true;
            array_append(&out, b);
            if (b->term == TERM_JMP)
                next = b->t;
            else if (b->term == TERM_BR)
            {
                struct block* first = (strategy & 1) ? b->t : b->f;
                struct block* second = (strategy & 1) ? b->f : b->t;

                /* Prefer the one that nothing else can fall into. */
                if ((strategy & 2) && !first->placed && !second->placed
                    && first->prevs.count > second->prevs.count)
                {
                    struct block* swap = first;
                    first = second;
                    second = swap;
                }
                next = !first->placed ? first : second;
            }
            b = (next && !next->placed) ? next : NULL;
        }
    }
    memcpy(code->blocks.item, out.item, out.count * sizeof(*out.item));
    free(out.item);
    for (i = 0; i < code->blocks.count; i++)
        code->blocks.item[i]->order = i;
}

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
        case CC_MI: return CC_PL;
        case CC_PL: return CC_MI;
        case CC_BS: return CC_BC;
        case CC_BC: return CC_BS;
        default: fatal("avr: condition left in branch");
    }
    return cc;
}

static const char* branch_name(enum cond cc)
{
    switch (cc)
    {
        case CC_EQ: return "breq";
        case CC_NE: return "brne";
        case CC_LT: return "brlt";
        case CC_GE: return "brge";
        case CC_LTU: return "brlo";
        case CC_GEU: return "brsh";
        case CC_MI: return "brmi";
        case CC_PL: return "brpl";
        default: fatal("avr: condition left in branch");
    }
    return NULL;
}

/* How a block ends.  Each may only grow, so the search terminates. */
#define JUMP_FAR 1    /* jmp and not rjmp */
#define BRANCH_FAR 2  /* the conditional branch skips a jump */

static struct block* next_block(struct code* code, struct block* b)
{
    return (b->order + 1 < code->blocks.count)
        ? code->blocks.item[b->order + 1] : NULL;
}

/* The target of the conditional branch and of the jump after it, if any. */
static void branch_shape(struct code* code, struct block* b,
    enum cond* cc, struct block** branch, struct block** jump)
{
    struct block* next = next_block(code, b);

    *cc = b->cc;
    *branch = b->t;
    *jump = b->f;
    if (b->t == next)
    {
        *cc = opposite(b->cc);
        *branch = b->f;
        *jump = b->t;
    }
    if (*jump == next)
        *jump = NULL;
}

static int term_size(struct code* code, struct block* b)
{
    int jump = (b->jump & JUMP_FAR) ? 4 : 2;

    switch (b->term)
    {
        case TERM_JMP:
            return b->t == next_block(code, b) ? 0 : jump;

        case TERM_BR:
        {
            enum cond cc;
            struct block* branch;
            struct block* other;
            int size;

            branch_shape(code, b, &cc, &branch, &other);
            size = 2;
            if (b->jump & BRANCH_FAR)
                size += jump; /* the branch skips a jump to its target */
            if (other)
                size += jump;
            return size;
        }

        case TERM_RET:
            return leave_size(code, b);

        case TERM_IJMP:
            return 2;

        case TERM_JSYM:
            return jump;

        default:
            fatal("avr: block without an end in %s", code->name);
    }
    return 0;
}

static bool in_reach(int from, int to, int bytes)
{
    int distance = to - (from + 2);

    return distance >= -bytes && distance <= bytes - 2;
}

static struct code* find_code(struct code** codes, int count, const char* name)
{
    int i;

    for (i = 0; i < count; i++)
        if (strcmp(codes[i]->name, name) == 0)
            return codes[i];
    return NULL;
}

/* Give every block an address, with the shortest jumps that reach. */
static int place_all(struct code** codes, int count)
{
    bool again = true;
    int address = 0;
    int i, j, m;

    for (i = 0; i < count; i++)
        for (j = 0; j < codes[i]->blocks.count; j++)
        {
            struct block* b = codes[i]->blocks.item[j];

            /* A bit test skips one instruction, always a jump. */
            b->jump = (b->term == TERM_BR && is_bit_test(b)) ? BRANCH_FAR : 0;
            if (b->term == TERM_JSYM && !find_code(codes, count, b->sym))
                b->jump = JUMP_FAR;
            for (m = 0; m < b->count; m++)
                if (b->code[m].op == OP_CALL)
                    b->code[m].d = !find_code(codes, count, b->code[m].sym);
        }

    while (again)
    {
        again = false;
        address = 0;
        for (i = 0; i < count; i++)
            for (j = 0; j < codes[i]->blocks.count; j++)
            {
                struct block* b = codes[i]->blocks.item[j];

                b->address = address;
                b->size = code_size(codes[i], b);
                address += b->size + term_size(codes[i], b);
            }

        for (i = 0; i < count; i++)
            for (j = 0; j < codes[i]->blocks.count; j++)
            {
                struct code* code = codes[i];
                struct block* b = code->blocks.item[j];
                int here = b->address;

                for (m = 0; m < b->count; m++)
                {
                    struct insn* insn = &b->code[m];

                    if (insn->op == OP_CALL && !insn->d)
                    {
                        struct code* target = find_code(codes, count, insn->sym);

                        if (!in_reach(here, target->entry->address, 4096))
                        {
                            insn->d = 1;
                            again = true;
                        }
                    }
                    here += avr_insn_size(code, insn);
                }

                if (b->term == TERM_JMP && !(b->jump & JUMP_FAR)
                    && b->t != next_block(code, b)
                    && !in_reach(here, b->t->address, 4096))
                {
                    b->jump |= JUMP_FAR;
                    again = true;
                }
                if (b->term == TERM_JSYM && !(b->jump & JUMP_FAR)
                    && !in_reach(here,
                        find_code(codes, count, b->sym)->entry->address, 4096))
                {
                    b->jump |= JUMP_FAR;
                    again = true;
                }
                if (b->term == TERM_BR)
                {
                    enum cond cc;
                    struct block* branch;
                    struct block* other;

                    branch_shape(code, b, &cc, &branch, &other);
                    if (!(b->jump & BRANCH_FAR)
                        && !in_reach(here, branch->address, 128))
                    {
                        b->jump |= BRANCH_FAR;
                        again = true;
                    }
                    /* Leave a margin for the two jumps. */
                    if (!(b->jump & JUMP_FAR)
                        && (((b->jump & BRANCH_FAR)
                                && !in_reach(here, branch->address, 4080))
                            || (other && !in_reach(here, other->address, 4080))))
                    {
                        b->jump |= JUMP_FAR;
                        again = true;
                    }
                }
            }
    }
    return address;
}

void avr_layout(struct code* code)
{
    int best = 0, bestsize = 0;
    int i;

    avr_find_prevs(code);
    for (i = 0; i < 4; i++)
    {
        int size;

        order_blocks(code, i);
        size = place_all(&code, 1);
        if (i == 0 || size < bestsize)
        {
            best = i;
            bestsize = size;
        }
    }
    order_blocks(code, best);
    code->size = place_all(&code, 1);
}

/* ------------------------------------------------------------------ */
/* Printing                                                            */
/* ------------------------------------------------------------------ */

static void line(const char* fmt, ...)
{
    va_list ap;

    va_start(ap, fmt);
    vfprintf(outputfile, fmt, ap);
    va_end(ap);
    fputc('\n', outputfile);
}

static const char* symbol_text(const struct insn* insn)
{
    if (insn->k == 0)
        return insn->sym;
    if (insn->k < 0)
        return aprintf("%s-%d", insn->sym, -insn->k);
    return aprintf("%s+%d", insn->sym, insn->k);
}

static const char* address_text(const struct insn* insn)
{
    return insn->sym ? symbol_text(insn) : aprintf("%d", insn->k & 0xffff);
}

static void print_adjust(const struct insn* insn)
{
    int k = adjustment(insn);

    if (is_adiw(insn))
        line("%s r%d, %d", k < 0 ? "sbiw" : "adiw", insn->d, k < 0 ? -k : k);
    else if (only_low(insn))
        line("subi r%d, %d", insn->d, -k & 0xff);
    else if ((k & 0xff) == 0)
        line("subi r%d, %d", insn->d2, (-k >> 8) & 0xff);
    else
    {
        line("subi r%d, %d", insn->d, -k & 0xff);
        line("sbci r%d, %d", insn->d2, (-k >> 8) & 0xff);
    }
}

/* An interrupt must not see half of a new stack pointer. */
static void print_stack_move(const char* lo, const char* hi)
{
    line("in r0, 63");
    line("cli");
    line("in r30, 61");
    line("in r31, 62");
    line("%s", lo);
    line("%s", hi);
    line("out 62, r31");
    line("out 61, r30");
    line("out 63, r0");
}

static void print_insn(struct code* code, const struct insn* insn)
{
    static const char* const two[] = {
        [OP_MOV] = "mov", [OP_MOVW] = "movw", [OP_ADD] = "add",
        [OP_ADC] = "adc", [OP_SUB] = "sub", [OP_SBC] = "sbc",
        [OP_AND] = "and", [OP_OR] = "or", [OP_EOR] = "eor",
        [OP_MUL] = "mul", [OP_CP] = "cp", [OP_CPC] = "cpc",
    };
    static const char* const immediate[] = {
        [OP_LDI] = "ldi", [OP_SUBI] = "subi", [OP_SBCI] = "sbci",
        [OP_ANDI] = "andi", [OP_ORI] = "ori", [OP_CPI] = "cpi",
    };
    static const char* const one[] = {
        [OP_POP] = "pop", [OP_COM] = "com", [OP_NEG] = "neg",
        [OP_INC] = "inc", [OP_DEC] = "dec", [OP_SWAP] = "swap",
        [OP_LSL] = "lsl", [OP_ROL] = "rol", [OP_LSR] = "lsr",
        [OP_ROR] = "ror", [OP_ASR] = "asr", [OP_TST] = "tst",
    };
    int i;

    #define IN(table) (insn->op < (int)(sizeof(table) / sizeof(*table)) \
        && table[insn->op])

    if (IN(two))
    {
        line("%s r%d, r%d", two[insn->op], insn->d, insn->s);
        return;
    }
    if (IN(immediate))
    {
        line("%s r%d, %d", immediate[insn->op], insn->d, insn->k & 0xff);
        return;
    }
    if (IN(one))
    {
        line("%s r%d", one[insn->op], insn->d);
        return;
    }
    #undef IN

    switch (insn->op)
    {
        case OP_NONE:
            break;

        case OP_LDLO:
        case OP_LDHI:
            line("ldi r%d, %s(%s)", insn->d,
                insn->op == OP_LDLO ? "lo8" : "hi8", symbol_text(insn));
            break;

        case OP_LDG:
            if (is_io(insn))
                line("in r%d, %d", insn->d, insn->k - 0x20);
            else
                line("lds r%d, %s", insn->d, address_text(insn));
            break;

        case OP_STG:
            if (is_io(insn))
                line("out %d, r%d", insn->k - 0x20, insn->s);
            else
                line("sts %s, r%d", address_text(insn), insn->s);
            break;

        case OP_LDZ:
        case OP_LDY:
            if (insn->k)
                line("ldd r%d, %c+%d", insn->d, insn->op == OP_LDZ ? 'Z' : 'Y',
                    insn->k);
            else
                line("ld r%d, %c", insn->d, insn->op == OP_LDZ ? 'Z' : 'Y');
            break;

        case OP_STZ:
        case OP_STY:
            if (insn->k)
                line("std %c+%d, r%d", insn->op == OP_STZ ? 'Z' : 'Y', insn->k,
                    insn->s);
            else
                line("st %c, r%d", insn->op == OP_STZ ? 'Z' : 'Y', insn->s);
            break;

        case OP_SBI:
        case OP_CBI:
            line("%s %d, %d", insn->op == OP_SBI ? "sbi" : "cbi", insn->k,
                insn->d);
            break;

        case OP_PUSH:
            line("push r%d", insn->s);
            break;

        case OP_ASP:
            if (insn->k >= -MAXPOPS && insn->k <= MAXPOPS)
            {
                for (i = 0; i < insn->k; i++)
                    line("pop r0");
                for (i = 0; i < -insn->k; i++)
                    line("push r0");
            }
            else
                print_stack_move(aprintf("subi r30, %d", -insn->k & 0xff),
                    aprintf("sbci r31, %d", (-insn->k >> 8) & 0xff));
            break;

        case OP_ADDSP:
            print_stack_move(aprintf("add r30, r%d", insn->s),
                aprintf("adc r31, r%d", insn->s2));
            break;

        case OP_SUBSP:
            print_stack_move(aprintf("sub r30, r%d", insn->s),
                aprintf("sbc r31, r%d", insn->s2));
            break;

        case OP_GETSPZ:
            line("in r30, 61");
            line("in r31, 62");
            break;

        case OP_GETSP:
            line("in r%d, 61", insn->d);
            line("in r%d, 62", insn->d2);
            line("subi r%d, 255", insn->d);
            line("sbci r%d, 255", insn->d2);
            break;

        case OP_SETSP:
            line("movw r30, r%d", insn->s);
            line("sbiw r30, 1");
            line("in r0, 63");
            line("cli");
            line("out 62, r31");
            line("out 61, r30");
            line("out 63, r0");
            break;

        case OP_GETFP:
            line("movw r%d, r28", insn->d);
            break;

        case OP_SETFP:
            line("movw r28, r%d", insn->s);
            break;

        case OP_ENTER:
            if (insn->k)
                line("ldi r30, %d", insn->k & 0xff);
            if (insn->k > 255)
                line("ldi r31, %d", insn->k >> 8);
            line("call .enter%s", insn->k == 0 ? "0" : insn->k > 255 ? "w" : "");
            break;

        case OP_ADDW:
            print_adjust(insn);
            break;

        case OP_ADIW:
            line("%s r%d, %d", insn->k > 0 ? "adiw" : "sbiw", insn->d,
                insn->k > 0 ? insn->k : -insn->k);
            break;

        case OP_SX:
            if (insn->d != insn->s)
                line("mov r%d, r%d", insn->d, insn->s);
            line("lsl r%d", insn->d);
            line("sbc r%d, r%d", insn->d, insn->d);
            break;

        case OP_CALL:
            line("%s %s", insn->d ? "call" : "rcall", insn->sym);
            break;

        case OP_ICALL:
            line("icall");
            break;

        default:
            fatal("avr: operation %d left in %s", insn->op, code->name);
    }
}

static const char* label_of(struct block* b, int serial)
{
    return aprintf(".L%d_%d", serial, b->id);
}

static void print_jump(struct block* from, struct block* to, int serial)
{
    line("%s %s", (from->jump & JUMP_FAR) ? "jmp" : "rjmp", label_of(to, serial));
}

static void print_term(struct code* code, struct block* b, int serial)
{
    switch (b->term)
    {
        case TERM_JMP:
            if (b->t != next_block(code, b))
                print_jump(b, b->t, serial);
            break;

        case TERM_BR:
        {
            enum cond cc;
            struct block* branch;
            struct block* other;

            branch_shape(code, b, &cc, &branch, &other);
            if (is_bit_test(b))
            {
                line("%s r%d, %d", cc == CC_BS ? "sbrc" : "sbrs", b->a[0],
                    (int)b->k);
                print_jump(b, branch, serial);
            }
            else if (b->jump & BRANCH_FAR)
            {
                line("%s 1f", branch_name(opposite(cc)));
                print_jump(b, branch, serial);
                line("1:");
            }
            else
                line("%s %s", branch_name(cc), label_of(branch, serial));
            if (other)
                print_jump(b, other, serial);
            break;
        }

        case TERM_RET:
            if (!code->framed)
                line("ret");
            else if (code->framesize == 0 && !b->k)
            {
                line("pop r28");
                line("pop r29");
                line("ret");
            }
            else
            {
                line("ldi r30, %d", code->framesize & 0xff);
                if (code->framesize > 255)
                    line("ldi r31, %d", code->framesize >> 8);
                line("jmp .leave%s", code->framesize > 255 ? "w" : "");
            }
            break;

        case TERM_IJMP:
            line("ijmp");
            break;

        case TERM_JSYM:
            line("%s %s", (b->jump & JUMP_FAR) ? "jmp" : "rjmp", b->sym);
            break;

        default:
            fatal("avr: unfinished block in %s", code->name);
    }
}

void avr_print(struct code** codes, int count)
{
    int i, j, m;

    place_all(codes, count);
    for (i = 0; i < count; i++)
    {
        struct code* code = codes[i];

        fprintf(outputfile, "\n.sect .text\n%s:\n", code->name);
        for (j = 0; j < code->blocks.count; j++)
        {
            struct block* b = code->blocks.item[j];

            if (b->pinned)
                for (m = 0; m < b->labels.count; m++)
                    line("%s:", b->labels.item[m]);
            if (b->prevs.count)
                line("%s:", label_of(b, i));
            for (m = 0; m < b->count; m++)
                print_insn(code, &b->code[m]);
            print_term(code, b, i);
        }
    }
}

/* vim: set sw=4 ts=4 expandtab : */
