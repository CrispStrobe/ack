#include "avr.h"
#include <ctype.h>

/* Reads the pseudo operations of one procedure.  Registers are named by their
 * low byte; the digit is the width in bytes.  An address is a base and an
 * offset, and the base is a register pair, `fp', a label, or 0 for an
 * absolute address.  A constant may be a sum of two.
 *
 *  movb d,a      mov2 d,a      mov4 d,a      ldk2 d,K      ldk4 d,K
 *  lda d,label,K pair4 d,lo,hi
 *  ld1 d,base,K  ld2, ld4      st1 a,base,K  st2, st4      lea d,K
 *  push2 a       push4 a       pop2 d        pop4 d        xchg2 a,b  xchg4
 *  add2 d,a,b    sub2 and2 or2 eor2 mul2, and the same with 4 except mul
 *  addk2 d,a,K   subk2 andk2 ork2 eork2 mulk2
 *  neg2 d,a      not2, neg4, not4
 *  shl2 d,a,K    shr2 (logical) sar2 (arithmetic)
 *  sxb d,a       zxh d        sx4 d,a       zx4 d,a
 *  hcall2 .f,d,a,b             hcallk2 .f,d,a,K            hcall4 .f,d,a,b
 *  hcalls4 .f,d,a,b  (b is an int)       hcallk4 .f,d,a,K
 *  cmp2 a,b      cmpk2 a,K     cmp4 a,b      then one of
 *  jeq T,F       jlt jltu jle jleu           seteq d       setlt ...
 *  jmp T         jsym label    jmpr a        call label    callr a
 *  asp K         addsp a       subsp a       getsp d       setsp a
 *  getfp d       setfp a       rets width
 *  frame locals,spills         private K,size              saveall
 *  volatile      vlocal K,size              leave
 */

#define MAXARGS 5

static struct code* code;
static struct block* bb;
static const char* line;     /* for messages */
static char* args[MAXARGS];
static int nargs;

static bool cmp_pending;
static int cmp_width;
static int cmp_a, cmp_b;
static bool cmp_isconst;
static uint32_t cmp_k;

struct block* avr_new_block(struct code* c)
{
    struct block* b = calloc(1, sizeof(*b));

    b->id = c->nextid++;
    b->depth = -1;
    array_append(&c->blocks, b);
    return b;
}

struct insn* avr_insert(struct block* b, int index, enum op op,
    int d, int s, int k)
{
    struct insn* insn;

    if (b->count == b->max)
    {
        b->max = b->max ? b->max * 2 : 16;
        b->code = realloc(b->code, b->max * sizeof(*b->code));
        if (!b->code)
            fatal("out of memory");
    }
    insn = &b->code[index];
    memmove(insn + 1, insn, (b->count - index) * sizeof(*insn));
    b->count++;
    memset(insn, 0, sizeof(*insn));
    insn->op = op;
    insn->d = d;
    insn->s = s;
    insn->k = k;
    insn->live = ~(regset_t)0;
    return insn;
}

struct insn* avr_add(struct block* b, enum op op, int d, int s, int k)
{
    return avr_insert(b, b->count, op, d, s, k);
}

void avr_remove(struct block* b, int index)
{
    b->count--;
    memmove(&b->code[index], &b->code[index + 1],
        (b->count - index) * sizeof(*b->code));
}

struct insn* avr_add_adjust(struct block* b, int d, int d2, int k)
{
    struct insn* insn = avr_add(b, OP_ADDW, d, 0, k);

    insn->d2 = d2;
    return insn;
}

struct code* avr_copy(struct code* from)
{
    struct code* to = calloc(1, sizeof(*to));
    struct block** map = calloc(from->nextid, sizeof(*map));
    int i;

    *to = *from;
    to->blocks.item = NULL;
    to->blocks.count = to->blocks.max = 0;
    for (i = 0; i < from->blocks.count; i++)
    {
        struct block* old = from->blocks.item[i];
        struct block* b = calloc(1, sizeof(*b));

        *b = *old;
        b->code = malloc((old->max + 1) * sizeof(*b->code));
        if (old->count > 0)
            memcpy(b->code, old->code, old->count * sizeof(*b->code));
        memset(&b->prevs, 0, sizeof(b->prevs));
        b->slotin = b->slotout = NULL;
        b->state = b->endstate = NULL;
        array_append(&to->blocks, b);
        map[old->id] = b;
    }
    for (i = 0; i < to->blocks.count; i++)
    {
        struct block* b = to->blocks.item[i];

        if (b->t)
            b->t = map[b->t->id];
        if (b->f)
            b->f = map[b->f->id];
    }
    to->entry = map[from->entry->id];
    free(map);
    return to;
}

NORETURN static void bad(const char* why)
{
    fatal("avr: %s in '%s' of %s", why, line, code->name);
}

static int reg(int arg)
{
    char* end;
    long r;

    if (arg >= nargs || args[arg][0] != 'r' || !isdigit((unsigned char)args[arg][1]))
        bad("register expected");
    r = strtol(args[arg] + 1, &end, 10);
    if (*end || r < 0 || r > 31)
        bad("bad register");
    return (int)r;
}

static bool is_reg(const char* s)
{
    if (*s++ != 'r' || !isdigit((unsigned char)*s))
        return false;
    while (isdigit((unsigned char)*s))
        s++;
    return *s == '\0';
}

static long long number(int arg)
{
    char* end;
    long long v;

    if (arg >= nargs)
        bad("missing constant");
    v = strtoll(args[arg], &end, 0);
    if (end == args[arg])
        bad("constant expected");
    if (*end == '+')
    {
        const char* rest = end + 1;

        v += strtoll(rest, &end, 0);
        if (end == rest)
            bad("constant expected");
    }
    if (*end)
        bad("constant expected");
    return v;
}

static struct insn* add(enum op op, int d, int s, int k)
{
    return avr_add(bb, op, d, s, k);
}

static void mov(int d, int s)
{
    if (d != s)
        add(OP_MOV, d, s, 0);
}

static void mov_n(int d, int s, int width)
{
    int i;

    for (i = 0; i < width; i++)
        mov(d + i, s + i);
}

static void constant(int d, int k)
{
    k &= 0xff;
    if (d >= 16)
        add(OP_LDI, d, 0, k);
    else
    {
        add(OP_LDI, 30, 0, k);
        add(OP_MOV, d, 30, 0);
    }
}

/* Moves that happen at the same time; r0 breaks a cycle. */
static void parallel(int* d, int* s, int count)
{
    bool done[8] = { false };
    int left = count;
    int i, j;

    while (left)
    {
        bool progress = false;

        for (i = 0; i < count; i++)
        {
            if (done[i])
                continue;
            for (j = 0; j < count; j++)
                if (!done[j] && j != i && s[j] == d[i])
                    break;
            if (j < count)
                continue;
            mov(d[i], s[i]);
            done[i] = true;
            left--;
            progress = true;
        }
        if (progress || !left)
            continue;
        for (i = 0; done[i]; i++)
            ;
        add(OP_MOV, 0, s[i], 0);
        for (j = 0; j < count; j++)
            if (!done[j] && j != i && s[j] == s[i])
                s[j] = 0;
        s[i] = 0;
    }
}

static void memory(bool store, int width)
{
    int r = reg(0);
    const char* base;
    int offset;
    int i;

    if (nargs != 3)
        bad("address expected");
    base = args[1];
    /* p[-1] and p[65535u] are the same address. */
    offset = (int16_t)number(2);

    if (!store && is_reg(base))
    {
        /* The result may overlap the register pair that holds the address.
         * That pair is loaded last, and its low byte waits in r0. */
        int p = reg(1);

        if (width > 1 && p + 1 >= r && p < r + width)
        {
            if (p < r || p + 1 >= r + width)
                bad("result overlaps half of the address");
            for (i = 0; i < width; i++)
                if (r + i != p && r + i != p + 1)
                    add(OP_LDP, r + i, p, offset + i)->s2 = p + 1;
            add(OP_LDP, 0, p, offset + p - r)->s2 = p + 1;
            add(OP_LDP, p + 1, p, offset + p + 1 - r)->s2 = p + 1;
            add(OP_MOV, p, 0, 0);
            return;
        }
    }

    if (store && is_reg(base))
    {
        /* This may be a 16-bit I/O register, which takes its high byte
         * first. */
        int p = reg(1);

        for (i = width - 1; i >= 0; i--)
            add(OP_STP, p, r + i, offset + i)->d2 = p + 1;
        return;
    }
    if (store && strcmp(base, "0") == 0)
    {
        for (i = width - 1; i >= 0; i--)
            add(OP_STG, 0, r + i, (offset + i) & 0xffff);
        return;
    }

    for (i = 0; i < width; i++)
    {
        struct insn* insn;

        if (strcmp(base, "fp") == 0)
            insn = store ? add(OP_STF, 0, r + i, offset + i)
                         : add(OP_LDF, r + i, 0, offset + i);
        else if (is_reg(base))
        {
            int p = reg(1);

            insn = add(OP_LDP, r + i, p, offset + i);
            insn->s2 = p + 1;
        }
        else
        {
            insn = store ? add(OP_STG, 0, r + i, offset + i)
                         : add(OP_LDG, r + i, 0, offset + i);
            if (strcmp(base, "0") != 0)
                insn->sym = strdup(base);
            else
                insn->k &= 0xffff;
        }
    }
}

/* d = a op b, where d may be a or b and pairs are equal or disjoint. */
static void binary(enum op first, enum op rest, bool commutes, int width)
{
    int d = reg(0), a = reg(1), b = reg(2);
    int i;

    if (d == b && d != a)
    {
        if (commutes)
        {
            b = a;
            a = d;
        }
        else
        {
            /* Subtract into the right operand. */
            static const int t[] = { 30, 31, 0, 1 };

            for (i = 0; i < width; i++)
                mov(t[i], a + i);
            for (i = 0; i < width; i++)
                add(i ? rest : first, t[i], b + i, 0);
            for (i = 0; i < width; i++)
                mov(d + i, t[i]);
            return;
        }
    }
    mov_n(d, a, width);
    for (i = 0; i < width; i++)
        add(i ? rest : first, d + i, b + i, 0);
}

static void adjust(int d, int k)
{
    k &= 0xffff;
    if (k)
        avr_add_adjust(bb, d, d + 1, k);
}

static void shift_left(int d, int a, int k)
{
    int i;

    if (k >= 8)
    {
        mov(d + 1, a);
        add(OP_LDI, d, 0, 0);
        for (i = 8; i < k; i++)
            add(OP_LSL, d + 1, 0, 0);
        return;
    }
    mov_n(d, a, 2);
    if (k == 7)
    {
        add(OP_LSR, d + 1, 0, 0);
        add(OP_MOV, d + 1, d, 0);
        add(OP_LDI, d, 0, 0);
        add(OP_ROR, d + 1, 0, 0);
        add(OP_ROR, d, 0, 0);
        return;
    }
    for (i = 0; i < k; i++)
    {
        add(OP_LSL, d, 0, 0);
        add(OP_ROL, d + 1, 0, 0);
    }
}

static void shift_right(int d, int a, int k, bool arithmetic)
{
    int i;

    if (arithmetic && k == 15)
    {
        add(OP_SX, d, a + 1, 0);
        add(OP_MOV, d + 1, d, 0);
        return;
    }
    if (k >= 8)
    {
        mov(d, a + 1);
        if (arithmetic)
            add(OP_SX, d + 1, d, 0);
        else
            add(OP_LDI, d + 1, 0, 0);
        for (i = 8; i < k; i++)
            add(arithmetic ? OP_ASR : OP_LSR, d, 0, 0);
        return;
    }
    mov_n(d, a, 2);
    if (k == 7)
    {
        add(OP_LSL, d, 0, 0);
        add(OP_MOV, d, d + 1, 0);
        if (arithmetic)
        {
            add(OP_ROL, d, 0, 0);
            add(OP_SBC, d + 1, d + 1, 0);
        }
        else
        {
            add(OP_LDI, d + 1, 0, 0);
            add(OP_ROL, d, 0, 0);
            add(OP_ROL, d + 1, 0, 0);
        }
        return;
    }
    for (i = 0; i < k; i++)
    {
        add(arithmetic ? OP_ASR : OP_LSR, d + 1, 0, 0);
        add(OP_ROR, d, 0, 0);
    }
}

static void multiply_add_high(int d, int t)
{
    add(OP_MOV, d, 0, 0);
    add(OP_MOV, d + 1, 1, 0);
    add(OP_ADD, d + 1, t, 0);
}

static void multiply(int d, int a, int b)
{
    add(OP_MUL, a + 1, b, 0);
    add(OP_MOV, 30, 0, 0);
    add(OP_MUL, a, b + 1, 0);
    add(OP_ADD, 30, 0, 0);
    add(OP_MUL, a, b, 0);
    multiply_add_high(d, 30);
}

/* The table only uses this for a multiplier that fits in one byte. */
static void multiply_constant(int d, int a, int k)
{
    add(OP_LDI, 30, 0, k);
    add(OP_MUL, a + 1, 30, 0);
    add(OP_MOV, 31, 0, 0);
    add(OP_MUL, a, 30, 0);
    multiply_add_high(d, 31);
}

static void negate(int d, int a, int width)
{
    int i;

    mov_n(d, a, width);
    if (width == 2)
    {
        add(OP_COM, d + 1, 0, 0);
        add(OP_NEG, d, 0, 0);
        add(OP_SBCI, d + 1, 0, 0xff);
        return;
    }
    /* r2-r9 take no immediates: -x is ~x - 0xffffffff. */
    for (i = 0; i < width; i++)
        add(OP_COM, d + i, 0, 0);
    add(OP_LDI, 30, 0, 0xff);
    for (i = 0; i < width; i++)
        add(i ? OP_SBC : OP_SUB, d + i, 30, 0);
}

/* Whole bytes move; `parallel' would be needed if d and a overlapped in
 * part, but both are quads. */
static void shift_long(int d, int a, int k, char kind)
{
    int bytes = k / 8;
    int bits = k % 8;
    int i;

    if (kind == 'l')
    {
        for (i = 3; i >= bytes; i--)
            mov(d + i, a + i - bytes);
        for (i = 0; i < bytes; i++)
            constant(d + i, 0);
        while (bits--)
            for (i = bytes; i < 4; i++)
                add(i == bytes ? OP_LSL : OP_ROL, d + i, 0, 0);
        return;
    }
    if (kind == 'a' && k == 31)
    {
        add(OP_SX, d, a + 3, 0);
        for (i = 1; i < 4; i++)
            mov(d + i, d);
        return;
    }
    for (i = 0; i + bytes < 4; i++)
        mov(d + i, a + i + bytes);
    if (bytes && kind == 'a')
    {
        /* d+3 still has the sign if d is a; d+3-bytes has it anyway. */
        add(OP_SX, d + 3, d + 3 - bytes, 0);
        for (i = 4 - bytes; i < 3; i++)
            mov(d + i, d + 3);
    }
    else
        for (i = 4 - bytes; i < 4; i++)
            constant(d + i, 0);
    while (bits--)
        for (i = 3 - bytes; i >= 0; i--)
            add(i != 3 - bytes ? OP_ROR : kind == 'a' ? OP_ASR : OP_LSR,
                d + i, 0, 0);
}

/* The helpers of libem take 16-bit operands in r24:r25 and r22:r23 and long
 * ones in r16-r19 and r20-r23, and return in place of the first. */
static void helper(int width, bool isconst, int rightwidth)
{
    const char* name = strdup(args[0]);
    int d = reg(1), a = reg(2);
    int first = (width == 2) ? 24 : 16;
    int second = (width == 2) ? 22 : 20;
    int from[8], to[8];
    int i;

    for (i = 0; i < width; i++)
    {
        to[i] = first + i;
        from[i] = a + i;
    }
    if (!isconst)
    {
        int b = reg(3);

        for (i = 0; i < rightwidth; i++)
        {
            to[width + i] = second + i;
            from[width + i] = b + i;
        }
    }
    parallel(to, from, isconst ? width : width + rightwidth);
    if (isconst)
    {
        int k = (int)number(3);

        for (i = 0; i < rightwidth; i++)
            add(OP_LDI, second + i, 0, (k >> (8 * i)) & 0xff);
    }
    add(OP_CALL, 0, 0, 0)->sym = name;
    mov_n(d, first, width);
}

static void start_compare(int width, bool isconst)
{
    cmp_pending = true;
    cmp_width = width;
    cmp_isconst = isconst;
    cmp_a = reg(0);
    if (isconst)
        cmp_k = (uint32_t)number(1) & 0xffff;
    else
        cmp_b = reg(1);
}

static void end_compare(const char* name)
{
    static const struct
    {
        const char* name;
        enum cond cc;
    } conds[] = {
        { "eq", CC_EQ }, { "lt", CC_LT }, { "ltu", CC_LTU },
        { "le", CC_LE }, { "leu", CC_LEU },
    };
    int i, j;

    for (i = 0; i < (int)(sizeof(conds) / sizeof(*conds)); i++)
        if (strcmp(conds[i].name, name) == 0)
            break;
    if (i == (int)(sizeof(conds) / sizeof(*conds)))
        bad("unknown condition");
    if (!cmp_pending)
        bad("no compare");
    cmp_pending = false;

    bb->term = TERM_CMP;
    bb->cc = conds[i].cc;
    bb->width = cmp_width;
    bb->isconst = cmp_isconst;
    bb->k = cmp_k;
    for (j = 0; j < cmp_width; j++)
    {
        bb->a[j] = cmp_a + j;
        bb->b[j] = cmp_b + j;
    }
}

static void set_from_compare(const char* name)
{
    int d = reg(0);
    struct block* yes;
    struct block* no;
    struct block* join;

    end_compare(name);
    yes = avr_new_block(code);
    no = avr_new_block(code);
    join = avr_new_block(code);
    bb->t = yes;
    bb->f = no;
    bb = yes;
    add(OP_LDI, d, 0, 1);
    add(OP_LDI, d + 1, 0, 0);
    yes->term = no->term = TERM_JMP;
    yes->t = no->t = join;
    bb = no;
    add(OP_LDI, d, 0, 0);
    add(OP_LDI, d + 1, 0, 0);
    bb = join;
}

static void exchange(int width)
{
    int a = reg(0), b = reg(1);
    int i;

    for (i = 0; i < width; i++)
    {
        add(OP_MOV, 0, a + i, 0);
        add(OP_MOV, a + i, b + i, 0);
        add(OP_MOV, b + i, 0, 0);
    }
}

static bool operation(const char* op)
{
    int i;

    #define IS(name) (strcmp(op, name) == 0)

    if (IS("movb"))
        mov(reg(0), reg(1));
    else if (IS("mov2"))
        mov_n(reg(0), reg(1), 2);
    else if (IS("mov4"))
        mov_n(reg(0), reg(1), 4);
    else if (IS("pair4"))
    {
        int from[4], to[4];

        for (i = 0; i < 4; i++)
        {
            to[i] = reg(0) + i;
            from[i] = reg(i < 2 ? 1 : 2) + i % 2;
        }
        parallel(to, from, 4);
    }
    else if (IS("ldk2") || IS("ldk4"))
    {
        long long k = number(1);

        for (i = 0; i < op[3] - '0'; i++)
            constant(reg(0) + i, (int)((k >> (8 * i)) & 0xff));
    }
    else if (IS("lda"))
    {
        const char* sym;

        if (nargs != 3)
            bad("label expected");
        sym = strdup(args[1]);
        add(OP_LDLO, reg(0), 0, (int)number(2))->sym = sym;
        add(OP_LDHI, reg(0) + 1, 0, (int)number(2))->sym = sym;
    }
    else if (IS("ld1") || IS("ld2") || IS("ld4"))
        memory(false, op[2] - '0');
    else if (IS("st1") || IS("st2") || IS("st4"))
        memory(true, op[2] - '0');
    else if (IS("lea"))
        add(OP_LEAF, reg(0), 0, (int)number(1))->d2 = reg(0) + 1;
    else if (IS("push2") || IS("push4"))
        for (i = op[4] - '0' - 1; i >= 0; i--)
            add(OP_PUSH, 0, reg(0) + i, 0);
    else if (IS("pop2") || IS("pop4"))
        for (i = 0; i < op[3] - '0'; i++)
            add(OP_POP, reg(0) + i, 0, 0);
    else if (IS("xchg2") || IS("xchg4"))
        exchange(op[4] - '0');
    else if (IS("add2") || IS("add4"))
        binary(OP_ADD, OP_ADC, true, op[3] - '0');
    else if (IS("sub2") || IS("sub4"))
        binary(OP_SUB, OP_SBC, false, op[3] - '0');
    else if (IS("and2") || IS("and4"))
        binary(OP_AND, OP_AND, true, op[3] - '0');
    else if (IS("or2") || IS("or4"))
        binary(OP_OR, OP_OR, true, op[2] - '0');
    else if (IS("eor2") || IS("eor4"))
        binary(OP_EOR, OP_EOR, true, op[3] - '0');
    else if (IS("mul2"))
        multiply(reg(0), reg(1), reg(2));
    else if (IS("mulk2"))
        multiply_constant(reg(0), reg(1), (int)number(2));
    else if (IS("addk2"))
    {
        mov_n(reg(0), reg(1), 2);
        adjust(reg(0), (int)number(2));
    }
    else if (IS("subk2"))
    {
        mov_n(reg(0), reg(1), 2);
        adjust(reg(0), -(int)number(2));
    }
    else if (IS("andk2") || IS("ork2") || IS("eork2"))
    {
        int k = (int)number(2);

        mov_n(reg(0), reg(1), 2);
        for (i = 0; i < 2; i++)
        {
            int byte = (k >> (8 * i)) & 0xff;

            if (op[0] == 'a')
                add(OP_ANDI, reg(0) + i, 0, byte);
            else if (op[0] == 'o')
                add(OP_ORI, reg(0) + i, 0, byte);
            else if (byte == 0xff)
                add(OP_COM, reg(0) + i, 0, 0);
            else if (byte)
            {
                add(OP_LDI, 30, 0, byte);
                add(OP_EOR, reg(0) + i, 30, 0);
            }
        }
    }
    else if (IS("neg2") || IS("neg4"))
        negate(reg(0), reg(1), op[3] - '0');
    else if (IS("not2") || IS("not4"))
    {
        mov_n(reg(0), reg(1), op[3] - '0');
        for (i = 0; i < op[3] - '0'; i++)
            add(OP_COM, reg(0) + i, 0, 0);
    }
    else if (IS("shl2"))
        shift_left(reg(0), reg(1), (int)number(2));
    else if (IS("shr2") || IS("sar2"))
        shift_right(reg(0), reg(1), (int)number(2), op[1] == 'a');
    else if (IS("sxb"))
    {
        mov(reg(0), reg(1));
        add(OP_SX, reg(0) + 1, reg(0), 0);
    }
    else if (IS("zxh"))
        add(OP_LDI, reg(0) + 1, 0, 0);
    else if (IS("sx4"))
    {
        mov_n(reg(0), reg(1), 2);
        add(OP_SX, reg(0) + 2, reg(1) + 1, 0);
        add(OP_MOV, reg(0) + 3, reg(0) + 2, 0);
    }
    else if (IS("zx4"))
    {
        mov_n(reg(0), reg(1), 2);
        constant(reg(0) + 2, 0);
        constant(reg(0) + 3, 0);
    }
    else if (IS("hcall2") || IS("hcall4"))
        helper(op[5] - '0', false, op[5] - '0');
    else if (IS("hcalls4"))
        helper(4, false, 2);
    else if (IS("hcallk2") || IS("hcallk4"))
        helper(op[6] - '0', true, 2);
    else if (IS("shl4") || IS("shr4") || IS("sar4"))
        shift_long(reg(0), reg(1), (int)number(2),
            op[1] == 'a' ? 'a' : op[2]);
    else if (IS("cmp2") || IS("cmp4"))
        start_compare(op[3] - '0', false);
    else if (IS("cmpk2"))
        start_compare(2, true);
    else if (strncmp(op, "set", 3) == 0 && !IS("setsp") && !IS("setfp"))
        set_from_compare(op + 3);
    else if (IS("jmp"))
    {
        bb->term = TERM_JMP;
        bb->tname = strdup(args[0]);
    }
    else if (IS("jsym"))
    {
        bb->term = TERM_JSYM;
        bb->sym = strdup(args[0]);
    }
    else if (IS("jmpr"))
    {
        bb->term = TERM_IJMP;
        bb->a[0] = reg(0);
        bb->a[1] = reg(0) + 1;
    }
    else if (op[0] == 'j')
    {
        end_compare(op + 1);
        if (nargs != 2)
            bad("two targets expected");
        bb->tname = strdup(args[0]);
        bb->fname = strdup(args[1]);
    }
    else if (IS("call"))
        add(OP_CALL, 0, 0, 0)->sym = strdup(args[0]);
    else if (IS("callr"))
        add(OP_ICALL, 0, reg(0), 0)->s2 = reg(0) + 1;
    else if (IS("asp"))
    {
        if (number(0))
            add(OP_ASP, 0, 0, (int)number(0));
    }
    else if (IS("addsp") || IS("subsp"))
    {
        add(op[0] == 'a' ? OP_ADDSP : OP_SUBSP, 0, reg(0), 0)->s2 = reg(0) + 1;
        code->uses_sp = true;
    }
    else if (IS("getsp"))
    {
        add(OP_GETSP, reg(0), 0, 0)->d2 = reg(0) + 1;
        code->uses_sp = true;
    }
    else if (IS("setsp"))
    {
        add(OP_SETSP, 0, reg(0), 0)->s2 = reg(0) + 1;
        code->uses_sp = true;
    }
    else if (IS("getfp"))
    {
        add(OP_GETFP, reg(0), 0, 0)->d2 = reg(0) + 1;
        code->uses_fp = true;
    }
    else if (IS("setfp"))
    {
        add(OP_SETFP, 0, reg(0), 0)->s2 = reg(0) + 1;
        code->uses_fp = true;
    }
    else if (IS("rets"))
    {
        if (code->retwidth < (int)number(0))
            code->retwidth = (int)number(0);
    }
    else if (IS("frame"))
    {
        code->locals = (int)number(0);
        code->spills = (int)number(1);
    }
    else if (IS("private"))
    {
        struct range* range = calloc(1, sizeof(*range));

        range->start = (int)number(0);
        range->end = range->start + (int)number(1);
        array_append(&code->private, range);
    }
    else if (IS("vlocal"))
    {
        struct range* range = calloc(1, sizeof(*range));

        range->start = (int)number(0);
        range->end = range->start + (int)number(1);
        array_append(&code->vlocals, range);
    }
    else if (IS("saveall"))
        code->saves = true;
    else if (IS("volatile"))
        code->has_volatile = true;
    else if (IS("leave"))
        bb->term = TERM_RET;
    else
        return false;
    return true;

    #undef IS
}

/* One operation; the operands are separated by commas. */
static void statement(char* s)
{
    char* op;
    char* p;

    while (isspace((unsigned char)*s))
        s++;
    if (*s == '\0' || *s == '!')
        return;
    line = strdup(s);

    op = s;
    while (*s && !isspace((unsigned char)*s))
        s++;
    if (*s)
        *s++ = '\0';

    nargs = 0;
    for (p = strtok(s, ", \t"); p; p = strtok(NULL, ", \t"))
    {
        if (nargs == MAXARGS)
            bad("too many operands");
        args[nargs++] = p;
    }

    /* Nothing after a jump can be reached. */
    if (bb->term == TERM_NONE && !operation(op))
        bad("unknown operation");
}

static struct block* find_label(const char* name)
{
    int i, j;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->labels.count; j++)
            if (strcmp(b->labels.item[j], name) == 0)
                return b;
    }
    return NULL;
}

/* The name a label has in the source, without platform_label's prefix. */
static const char* source_name(const char* label)
{
    return (label[0] == '_') ? label + 1 : label;
}

static void resolve_labels(void)
{
    int i, j;

    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        if (b->tname && !(b->t = find_label(b->tname)))
        {
            if (b->term != TERM_JMP)
                fatal("avr: no block %s in %s", b->tname, code->name);
            b->term = TERM_JSYM;
            b->sym = b->tname;
        }
        if (b->fname && !(b->f = find_label(b->fname)))
            fatal("avr: no block %s in %s", b->fname, code->name);
    }

    /* Blocks whose address is in a register or in a data word. */
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];

        for (j = 0; j < b->labels.count; j++)
            if (data_label_needed(source_name(b->labels.item[j])))
                b->pinned = true;
        for (j = 0; j < b->count; j++)
            if (b->code[j].op == OP_LDLO)
            {
                struct block* target = find_label(b->code[j].sym);

                if (target)
                    target->pinned = true;
            }
    }
    code->entry = code->blocks.item[0];
    code->entry->pinned = false;
}

struct code* avr_expand(const char* name, char* text)
{
    char* next;

    code = calloc(1, sizeof(*code));
    code->name = strdup(name);
    bb = NULL;
    cmp_pending = false;

    for (; text; text = next)
    {
        size_t length;

        next = strchr(text, '\n');
        if (next)
            *next++ = '\0';

        length = strlen(text);
        if (length && text[length - 1] == ':')
        {
            /* Several labels in a row name one block. */
            if (!bb || bb->count || bb->term != TERM_NONE || !bb->labels.count)
            {
                struct block* old = bb;

                bb = avr_new_block(code);
                if (old && old->term == TERM_NONE)
                {
                    old->term = TERM_JMP;
                    old->t = bb;
                }
            }
            text[length - 1] = '\0';
            array_append(&bb->labels, strdup(text));
        }
        else
            statement(text);
    }
    if (!bb)
        fatal("avr: %s has no code", name);
    /* EM code may end in a call that does not return, such as _hlt. */
    if (bb->term == TERM_NONE)
        bb->term = TERM_RET;

    resolve_labels();
    return code;
}

/* vim: set sw=4 ts=4 expandtab : */
