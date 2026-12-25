#include "simplify_internal.h"

/* ------------------------------------------------------------------ */
/* Values                                                              */
/* ------------------------------------------------------------------ */

/* Every byte has a value number.  0 to 255 are constants; the others index
 * the table below.  Equal numbers are equal bytes. */

#define VALUE_HASH 1024

struct value* avr_s_values;
static int value_count, value_max;
static int value_hash[VALUE_HASH];

void avr_s_reset_values(void)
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
        for (id = value_hash[h]; id; id = avr_s_values[id].next)
        {
            struct value* v = &avr_s_values[id];

            if (v->kind == kind && v->k == k && v->a == a && v->b == b
                && (v->sym == sym || (v->sym && sym && !strcmp(v->sym, sym))))
                return id;
        }
    }
    if (value_count >= value_max)
    {
        value_max = value_max ? value_max * 2 : 4096;
        avr_s_values = realloc(avr_s_values, value_max * sizeof(*avr_s_values));
        if (!avr_s_values)
            fatal("out of memory");
    }
    id = value_count++;
    avr_s_values[id].kind = kind;
    avr_s_values[id].sym = sym;
    avr_s_values[id].k = k;
    avr_s_values[id].a = a;
    avr_s_values[id].b = b;
    avr_s_values[id].next = 0;
    if (kind != VAL_OPAQUE)
    {
        avr_s_values[id].next = value_hash[h];
        value_hash[h] = id;
    }
    return id;
}

int avr_s_fresh(void)
{
    return make_value(VAL_OPAQUE, NULL, 0, 0, 0);
}


struct code* avr_s_code;
struct state* avr_s_now;
int avr_s_clock;

void avr_s_set_reg(int r, int value)
{
    avr_s_now->reg[r] = value;
    avr_s_now->stamp[r] = ++avr_s_clock;
}

struct cell* avr_s_find_cell(enum space space, const char* sym, int k,
    int a, int b)
{
    int i;

    for (i = 0; i < avr_s_now->cells; i++)
    {
        struct cell* c = &avr_s_now->cell[i];

        if (c->space == space && c->k == k && c->a == a && c->b == b
            && (c->sym == sym || (c->sym && sym && !strcmp(c->sym, sym))))
            return c;
    }
    return NULL;
}

static void set_cell(enum space space, const char* sym, int k, int a, int b,
    int value)
{
    struct cell* c = avr_s_find_cell(space, sym, k, a, b);

    if (!c)
    {
        if (avr_s_now->cells == MAXCELLS)
        {
            memmove(&avr_s_now->cell[0], &avr_s_now->cell[1],
                (MAXCELLS - 1) * sizeof(avr_s_now->cell[0]));
            avr_s_now->cells--;
        }
        c = &avr_s_now->cell[avr_s_now->cells++];
        c->space = space;
        c->sym = sym;
        c->k = k;
        c->a = a;
        c->b = b;
    }
    c->value = value;
}

/* Forget cells that a store may have avr_s_changed.  `frame' is a store to a frame
 * byte, which no global name reaches. */
static void forget_cells(bool globals, bool frame, int a, int b, bool samebase)
{
    int i, j;

    for (i = j = 0; i < avr_s_now->cells; i++)
    {
        struct cell* c = &avr_s_now->cell[i];
        bool drop = false;

        switch (c->space)
        {
            case SPACE_FRAME:
                drop = frame && !avr_s_is_private(avr_s_code, c->k);
                break;

            case SPACE_GLOBAL:
                drop = globals;
                break;

            case SPACE_POINTER:
                drop = !(samebase && c->a == a && c->b == b);
                break;
        }
        if (!drop)
            avr_s_now->cell[j++] = *c;
    }
    avr_s_now->cells = j;
}

/* The register that has held the value of r longest. */
static int best(int r)
{
    int v = avr_s_now->reg[r];
    int found = r;
    int i;

    for (i = 0; i < 32; i++)
        if (avr_s_now->reg[i] == v && avr_s_now->stamp[i] < avr_s_now->stamp[found])
            found = i;
    return found;
}

static int find_pair(int lo, int hi)
{
    int found = -1;
    int i;

    for (i = 0; i < 32; i += 2)
        if (avr_s_now->reg[i] == lo && avr_s_now->reg[i + 1] == hi
            && (found < 0 || avr_s_now->stamp[i] < avr_s_now->stamp[found]))
            found = i;
    return found;
}

void avr_s_best_pair(int* lo, int* hi)
{
    int p = find_pair(avr_s_now->reg[*lo], avr_s_now->reg[*hi]);

    if (p >= 0 && (avr_s_now->stamp[p] < avr_s_now->stamp[*lo] || *hi != *lo + 1 || (*lo & 1)))
    {
        if (p != *lo)
            avr_s_changed = true;
        *lo = p;
        *hi = p + 1;
    }
}

void avr_s_use(int* r)
{
    int b = best(*r);

    if (b != *r)
    {
        *r = b;
        avr_s_changed = true;
    }
}

/* The same for a store that may have to make its address in Z first. */
static void use_for_store(int* r)
{
    int b = best(*r);

    if (b != 30 && b != 31)
        avr_s_use(r);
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
    if (avr_s_values[lo].k != avr_s_values[hi].k)
        return false;
    if (avr_s_values[lo].kind == VAL_FRAMELO && avr_s_values[hi].kind == VAL_FRAMEHI)
    {
        *kind = VAL_FRAMELO;
        *k = avr_s_values[lo].k;
        return true;
    }
    if (avr_s_values[lo].kind == VAL_SYMLO && avr_s_values[hi].kind == VAL_SYMHI
        && strcmp(avr_s_values[lo].sym, avr_s_values[hi].sym) == 0)
    {
        *kind = VAL_SYMLO;
        *sym = avr_s_values[lo].sym;
        *k = avr_s_values[lo].k;
        return true;
    }
    return false;
}

/* Only the assembler of the defining module can split sym+k into lo8 and
 * hi8; a relocation for another module has no room for the whole offset. */
bool avr_s_is_local_symbol(const char* sym)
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
        && avr_s_values[lo].kind == VAL_ADDLO && avr_s_values[hi].kind == VAL_ADDHI
        && avr_s_values[lo].k == avr_s_values[hi].k && avr_s_values[lo].a == avr_s_values[hi].a
        && avr_s_values[lo].b == avr_s_values[hi].b)
    {
        k += avr_s_values[lo].k;
        hi = avr_s_values[lo].b;
        lo = avr_s_values[lo].a;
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
        if (avr_s_now->reg[i] == v && (found < 0 || avr_s_now->stamp[i] < avr_s_now->stamp[found]))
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
    int vlo = avr_s_now->reg[*lo], vhi = avr_s_now->reg[*hi];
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
            if (avr_s_code->has_volatile && !avr_s_is_volatile_local(avr_s_code, insn->k))
            {
                /* The access through the pointer may be the volatile one. */
                struct range* range = calloc(1, sizeof(*range));

                range->start = insn->k;
                range->end = insn->k + 1;
                array_append(&avr_s_code->vlocals, range);
            }
        }
        else
        {
            insn->op = store ? OP_STG : OP_LDG;
            insn->sym = (kind == VAL_SYMLO) ? sym : NULL;
            insn->k = insn->sym ? (int16_t)k : k;
        }
        avr_s_changed = true;
        return;
    }
    if (!IS_CONST(vlo) && !IS_CONST(vhi)
        && avr_s_values[vlo].kind == VAL_ADDLO && avr_s_values[vhi].kind == VAL_ADDHI
        && avr_s_values[vlo].k == avr_s_values[vhi].k && avr_s_values[vlo].a == avr_s_values[vhi].a
        && avr_s_values[vlo].b == avr_s_values[vhi].b)
    {
        int offset = (int16_t)(avr_s_values[vlo].k + insn->k);
        int p = find_pair(avr_s_values[vlo].a, avr_s_values[vlo].b);

        if (p >= 0 && p != 30 && offset >= 0 && offset <= 63)
        {
            *lo = p;
            *hi = p + 1;
            insn->k = offset;
            avr_s_changed = true;
            return;
        }
    }
    avr_s_best_pair(lo, hi);
}

/* An access through Z leaves Z alone, but the other forms may avr_s_use it as
 * scratch.  Keep the access if a later one still needs Z. */
static void resolve_pointer(struct insn* insn, bool store)
{
    struct insn old = *insn;
    bool oldchanged = avr_s_changed;
    regset_t uses, before, after;

    avr_effects(insn, &uses, &before);
    find_address(insn, store);
    avr_effects(insn, &uses, &after);
    if (after & ~before & PAIR(30) & insn->live)
    {
        *insn = old;
        avr_s_changed = oldchanged;
    }
}

static bool flags_live(struct insn* insn)
{
    return (insn->live & FLAGS) != 0;
}

/* d op= s with constant or equal operands.  Returns true if insn avr_s_changed. */
static bool fold_logic(struct block* block, int i)
{
    struct insn* insn = &block->code[i];
    int a = avr_s_now->reg[insn->d];
    int b;

    if (flags_live(insn))
        return false;
    switch (insn->op)
    {
        case OP_ADD:
        case OP_SUB:
            b = avr_s_now->reg[insn->s];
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
            if (IS_CONST(a) && insn->op == OP_ADD && !avr_s_code->lowered)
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
            b = avr_s_now->reg[insn->s];
            if (!IS_CONST(b) && IS_CONST(a) && insn->d >= 16
                && insn->op != OP_EOR && a != 0 && a != 0xff && !avr_s_code->lowered)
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
    if (IS_CONST(avr_s_now->reg[lo->s]) && IS_CONST(avr_s_now->reg[hi->s]))
    {
        k = avr_s_now->reg[lo->s] | (avr_s_now->reg[hi->s] << 8);
        if (!add)
            k = -k;
        lo->op = OP_ADDW;
        lo->d2 = hi->d;
        lo->s = 0;
        lo->k = k & 0xffff;
        hi->op = OP_NONE;
        avr_s_changed = true;
        return true;
    }
    if (add && IS_CONST(avr_s_now->reg[lo->d]) && IS_CONST(avr_s_now->reg[hi->d])
        && lo->s != hi->d)
    {
        int d = lo->d, d2 = hi->d;

        k = avr_s_now->reg[d] | (avr_s_now->reg[d2] << 8);
        lo->op = hi->op = OP_MOV;
        avr_insert(b, i + 2, OP_ADDW, d, 0, k)->d2 = d2;
        b->code[i + 2].live = b->code[i + 1].live;
        avr_s_changed = true;
        return true;
    }
    return false;
}

static void clobber(regset_t defs)
{
    int r;

    for (r = 0; r < 32; r++)
        if (defs & R(r))
            avr_s_set_reg(r, avr_s_fresh());
}

static bool may_forward(int k)
{
    return !avr_s_is_volatile_local(avr_s_code, k);
}

static void load_result(struct insn* insn, enum space space, const char* sym,
    int k, int a, int b)
{
    struct cell* c = avr_s_find_cell(space, sym, k, a, b);
    int v;

    if (c)
    {
        v = c->value;
        if (avr_s_now->reg[insn->d] == v)
        {
            insn->op = OP_NONE;
            avr_s_changed = true;
            return;
        }
        if (rematerialize(insn, insn->d, v))
            avr_s_changed = true;
        avr_s_set_reg(insn->d, v);
        return;
    }
    v = avr_s_fresh();
    set_cell(space, sym, k, a, b, v);
    avr_s_set_reg(insn->d, v);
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


void avr_s_visit_insn(struct block* b, int i)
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
            avr_s_use(&insn->s);
            v = avr_s_now->reg[insn->s];
            if (avr_s_now->reg[insn->d] == v)
            {
                insn->op = OP_NONE;
                avr_s_changed = true;
                return;
            }
            if (IS_CONST(v) && insn->d >= 16 && !avr_s_code->lowered)
            {
                insn->op = OP_LDI;
                insn->k = v;
                avr_s_changed = true;
            }
            avr_s_set_reg(insn->d, v);
            return;

        case OP_LDI:
        case OP_LDLO:
        case OP_LDHI:
            v = (insn->op == OP_LDI) ? insn->k
                : make_value(insn->op == OP_LDLO ? VAL_SYMLO : VAL_SYMHI,
                    insn->sym, insn->k, 0, 0);
            if (avr_s_now->reg[insn->d] == v)
            {
                insn->op = OP_NONE;
                avr_s_changed = true;
                return;
            }
            avr_s_set_reg(insn->d, v);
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
            v = avr_s_now->reg[insn->s];
            avr_s_note_slot_store(insn->k, v);
            if (may_forward(insn->k))
            {
                struct cell* c = avr_s_find_cell(SPACE_FRAME, NULL, insn->k, 0, 0);

                if (c && c->value == v)
                {
                    insn->op = OP_NONE;
                    avr_s_changed = true;
                    return;
                }
            }
            if (!avr_s_is_private(avr_s_code, insn->k))
                forget_cells(false, false, 0, 0, false);
            if (may_forward(insn->k))
                set_cell(SPACE_FRAME, NULL, insn->k, 0, 0, v);
            clobber_scratch(insn, -1);
            return;

        case OP_LDG:
            if (insn->sym && !avr_s_code->has_volatile)
                load_result(insn, SPACE_GLOBAL, insn->sym, insn->k, 0, 0);
            else
                avr_s_set_reg(insn->d, avr_s_fresh());
            return;

        case OP_STG:
            avr_s_use(&insn->s);
            v = avr_s_now->reg[insn->s];
            if (insn->sym && !avr_s_code->has_volatile)
            {
                struct cell* c = avr_s_find_cell(SPACE_GLOBAL, insn->sym, insn->k, 0, 0);

                if (c && c->value == v)
                {
                    insn->op = OP_NONE;
                    avr_s_changed = true;
                    return;
                }
            }
            forget_cells(data_has_aliases, false, 0, 0, false);
            if (insn->sym && !avr_s_code->has_volatile)
                set_cell(SPACE_GLOBAL, insn->sym, insn->k, 0, 0, v);
            return;

        case OP_LDP:
            resolve_pointer(insn, false);
            if (insn->op != OP_LDP)
                goto again;
            v = avr_s_now->reg[insn->s];
            v2 = avr_s_now->reg[insn->s2];
            if (!avr_s_code->has_volatile)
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
            v = avr_s_now->reg[insn->d];
            v2 = avr_s_now->reg[insn->d2];
            forget_cells(true, true, v, v2, true);
            if (!avr_s_code->has_volatile)
                set_cell(SPACE_POINTER, NULL, insn->k, v, v2, avr_s_now->reg[insn->s]);
            clobber_scratch(insn, -1);
            return;

        case OP_LEAF:
        {
            int p;

            v = make_value(VAL_FRAMELO, NULL, insn->k, 0, 0);
            v2 = make_value(VAL_FRAMEHI, NULL, insn->k, 0, 0);
            if (avr_s_now->reg[insn->d] == v && avr_s_now->reg[insn->d2] == v2)
            {
                insn->op = OP_NONE;
                avr_s_changed = true;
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
                avr_s_changed = true;
                avr_s_set_reg(b->code[i].d, v);
                return; /* the second move is next */
            }
            avr_s_set_reg(insn->d, v);
            avr_s_set_reg(insn->d2, v2);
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
                avr_s_changed = true;
                return;
            }
            add_values(avr_s_now->reg[d], avr_s_now->reg[d2], insn->k, &v, &v2);
            if (avr_s_now->reg[d] == v && avr_s_now->reg[d2] == v2)
            {
                insn->op = OP_NONE;
                avr_s_changed = true;
                return;
            }
            if (!avr_s_code->lowered && address_of(v, v2, &kind, &sym, &k))
            {
                if (kind == VAL_FRAMELO)
                {
                    insn->op = OP_LEAF;
                    insn->k = k;
                    avr_s_changed = true;
                    goto again;
                }
                if (kind == VAL_OPAQUE || avr_s_is_local_symbol(sym))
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
                    avr_s_changed = true;
                    avr_s_set_reg(d, v);
                    return;
                }
            }
            avr_s_set_reg(d, v);
            avr_s_set_reg(d2, v2);
            return;
        }

        case OP_ADD:
        case OP_SUB:
            avr_s_use(&insn->s);
            if (fold_add(b, i))
            {
                insn = &b->code[i];
                goto again;
            }
            if ((insn->op == OP_ADD || insn->op == OP_SUB) && fold_logic(b, i))
            {
                insn = &b->code[i];
                avr_s_changed = true;
                goto again;
            }
            break;

        case OP_AND:
        case OP_OR:
        case OP_EOR:
            avr_s_use(&insn->s);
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
                avr_s_changed = true;
                goto again;
            }
            break;

        case OP_SX:
            avr_s_use(&insn->s);
            v = avr_s_now->reg[insn->s];
            v2 = IS_CONST(v) ? ((v & 0x80) ? 0xff : 0)
                : avr_s_values[v].kind == VAL_SX ? v
                : make_value(VAL_SX, NULL, 0, v, 0);
            if (avr_s_now->reg[insn->d] == v2)
            {
                insn->op = OP_NONE;
                avr_s_changed = true;
                return;
            }
            if (rematerialize(insn, insn->d, v2))
            {
                avr_s_changed = true;
                goto again;
            }
            avr_s_set_reg(insn->d, v2);
            return;

        case OP_ADC:
        case OP_SBC:
            if (insn->s != insn->d)
                avr_s_use(&insn->s);
            break;

        case OP_PUSH:
        case OP_STZ:
        case OP_STY:
        case OP_STX:
        case OP_STXP:
            avr_s_use(&insn->s);
            break;

        case OP_MUL:
        case OP_CP:
        case OP_CPC:
            avr_s_use(&insn->d);
            avr_s_use(&insn->s);
            break;

        case OP_TST:
            avr_s_use(&insn->d);
            break;

        case OP_ICALL:
        {
            enum value_kind kind;
            const char* sym;
            int k;

            if (avr_s_code->lowered)
                break;
            if (address_of(avr_s_now->reg[insn->s], avr_s_now->reg[insn->s2], &kind, &sym, &k)
                && kind == VAL_SYMLO && k == 0)
            {
                insn->op = OP_CALL;
                insn->sym = sym;
                avr_s_changed = true;
                goto again;
            }
            avr_s_best_pair(&insn->s, &insn->s2);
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
