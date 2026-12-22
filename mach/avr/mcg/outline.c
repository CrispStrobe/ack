#include "avr.h"

/* Replaces instruction sequences that a module repeats by calls of one copy.
 *
 * This is the last pass before the output, over all procedures of a module.
 * A sequence stays inside one block and does not touch the stack pointer.  The
 * extra return address of the rcall is below Y, so frame accesses are not
 * affected, but a called procedure would find its arguments two bytes off.  A
 * call may therefore only be the last instruction: the copy then ends in a
 * jump, and the procedure returns to the place that called the copy.  A
 * sequence that includes the end of a procedure is jumped to.
 *
 * rcall and ret do not change flags or registers. */

#define MAXLENGTH 48  /* instructions in a sequence */
#define MINSAVING 4   /* bytes; a smaller gain is not worth the time */

struct place
{
    struct code* code;
    struct block* block;
    int index;       /* of the instruction; block->count is the end */
    int id;          /* equal instructions have equal ids */
    int size;
    enum { MIDDLE, LAST, NEVER } kind; /* where a sequence may have it */
    int next;        /* hash chains: of equal sequences, */
    int next_sample; /* and of samples */
    /* Of the sequence of the current length that starts here: */
    unsigned hash;
    int length;      /* 0 if there is none */
    int total;       /* size */
};

static struct code** module;
static int module_count;

static struct place* places;
static int place_count, place_max;

static int samples[8192]; /* chains of the first place of each id */
#define SAMPLES ((int)(sizeof(samples) / sizeof(*samples)))

static int near; /* size of a call or jump inside the module */

/* What a call or a jump takes. */
static int transfer_size(const char* sym)
{
    int i;

    for (i = 0; i < module_count; i++)
        if (strcmp(module[i]->name, sym) == 0)
            return near;
    return 4;
}

/* The parts of .enter and .leave that differ are ordinary constants. */
static void expose_frames(struct code* code)
{
    int i, j;

    if (!code->framed)
        return;
    for (i = 0; i < code->blocks.count; i++)
    {
        struct block* b = code->blocks.item[i];
        int n = code->framesize;

        for (j = 0; j < b->count; j++)
            if (b->code[j].op == OP_ENTER)
            {
                int k = b->code[j].k;

                b->code[j].op = OP_CALL;
                b->code[j].sym = k > 255 ? ".enterw" : k ? ".enter" : ".enter0";
                if (k > 255)
                    avr_insert(b, j++, OP_LDI, 31, 0, k >> 8);
                if (k)
                    avr_insert(b, j++, OP_LDI, 30, 0, k & 0xff);
            }
        if (b->term == TERM_RET && (n || b->k))
        {
            avr_add(b, OP_LDI, 30, 0, n & 0xff);
            if (n > 255)
                avr_add(b, OP_LDI, 31, 0, n >> 8);
            b->term = TERM_JSYM;
            b->sym = n > 255 ? ".leavew" : ".leave";
        }
    }
}

static struct insn* insn_of(struct place* p)
{
    return p->index < p->block->count ? &p->block->code[p->index] : NULL;
}

static bool same_place(struct place* a, struct place* b)
{
    struct insn* x = insn_of(a);
    struct insn* y = insn_of(b);

    if (a->kind != b->kind || !x != !y)
        return false;
    if (x)
        return avr_same_insn(x, y);
    if (a->block->term != b->block->term)
        return false;
    if (a->block->term == TERM_JSYM)
        return strcmp(a->block->sym, b->block->sym) == 0;
    /* A return without a helper: pops, or not. */
    return a->code->framed == b->code->framed;
}

static unsigned hash_place(struct place* p)
{
    struct insn* insn = insn_of(p);
    const char* sym = insn ? insn->sym
        : p->block->term == TERM_JSYM ? p->block->sym : NULL;
    unsigned h = insn ? insn->op + 1 : 0;

    if (insn)
        h = (((h * 31 + insn->d) * 31 + insn->d2) * 31 + insn->s) * 31
            + (unsigned)insn->k;
    while (sym && *sym)
        h = h * 31 + (unsigned char)*sym++;
    return (h ^ (h >> 13)) % SAMPLES;
}

static void add_place(struct code* code, struct block* b, int index)
{
    struct place* p;
    unsigned h;
    int i;

    if (place_count == place_max)
    {
        place_max = place_max ? place_max * 2 : 4096;
        places = realloc(places, place_max * sizeof(*places));
        if (!places)
            fatal("out of memory");
    }
    p = &places[place_count++];
    p->code = code;
    p->block = b;
    p->index = index;
    p->kind = MIDDLE;
    if (index == b->count)
    {
        p->kind = (b->term == TERM_JSYM || b->term == TERM_RET) ? LAST : NEVER;
    }
    else
    {
        switch (b->code[index].op)
        {
            case OP_CALL:
                p->kind = LAST;
                break;

            case OP_ICALL: case OP_PUSH: case OP_POP: case OP_ASP:
            case OP_GETSPZ: case OP_GETSP: case OP_SETSP: case OP_ADDSP:
            case OP_SUBSP: case OP_SETFP: case OP_ENTER:
                p->kind = NEVER;
                break;

            default:
                break;
        }
    }

    p->id = place_count - 1;
    h = hash_place(p);
    if (p->kind != NEVER)
        for (i = samples[h]; i >= 0; i = places[i].next_sample)
            if (same_place(&places[i], p))
            {
                p->id = i;
                p->size = places[i].size;
                return;
            }

    if (index == b->count)
        p->size = (b->term == TERM_JSYM) ? transfer_size(b->sym)
            : code->framed ? 6 : 2;
    else if (b->code[index].op == OP_CALL)
        p->size = transfer_size(b->code[index].sym);
    else
        p->size = avr_insn_size(code, &b->code[index]);
    if (p->kind != NEVER)
    {
        p->next_sample = samples[h];
        samples[h] = place_count - 1;
    }
}

/* Whether the sequences of `length' at a and b are equal. */
static bool same_sequence(int a, int b, int length)
{
    int i;

    for (i = 0; i < length; i++)
        if (places[a + i].id != places[b + i].id)
            return false;
    return true;
}

static struct
{
    int first, length, saving;
} best;

/* Find the most profitable sequence of one length.  Called for lengths from 1
 * up, so that the sequences of the last length can be made longer. */
static void search(int length)
{
    static int head[8192];
    enum { HASH = sizeof(head) / sizeof(*head) };
    int i, j;

    for (i = 0; i < HASH; i++)
        head[i] = -1;
    for (i = 0; i < place_count; i++)
    {
        struct place* p = &places[i];
        struct place* last = p + length - 1;
        unsigned h;

        if (length == 1)
        {
            p->length = p->hash = p->total = 0;
        }
        if (p->length != length - 1)
            continue;
        /* A sequence that ends in a call or an end cannot go on. */
        if (i + length > place_count || last->kind == NEVER
            || last->block != p->block
            || (length > 1 && last[-1].kind == LAST))
            continue;
        p->length = length;
        p->hash = p->hash * 31 + (unsigned)last->id + 1;
        p->total += last->size;
        h = (p->hash ^ (p->hash >> 13)) % HASH;
        /* The chains hold later places first. */
        p->next = head[h];
        head[h] = i;
    }
    for (i = place_count - 1; i >= 0; i--)
    {
        struct place* p = &places[i];
        int count = 1;
        int limit = i;    /* what is taken already starts here */
        int saving;

        if (p->length != length || p->next < 0)
            continue;
        for (j = p->next; j >= 0; j = places[j].next)
            if (j + length <= limit && places[j].hash == p->hash
                && same_sequence(i, j, length))
            {
                count++;
                limit = j;
            }
        /* A last call becomes a jump, and an end stays what it is. */
        saving = count * (p->total - near) - p->total
            - (places[i + length - 1].kind == LAST ? 0 : 2);
        if (saving > best.saving)
        {
            best.saving = saving;
            best.first = i;
            best.length = length;
        }
    }
}

/* Move the best sequence to a procedure of its own. */
static struct code* extract(int serial)
{
    struct code* piece = calloc(1, sizeof(*piece));
    struct place* first = &places[best.first];
    struct place* last = &places[best.first + best.length - 1];
    bool ends = !insn_of(last);
    bool calls = !ends && last->kind == LAST;
    int i, j;
    int limit = place_count;
    struct block* b;

    piece->name = strdup(aprintf(".O%d", serial));
    piece->lowered = true;
    b = avr_new_block(piece);
    piece->entry = b;
    for (i = 0; i < best.length - (ends || calls); i++)
    {
        struct insn insn = *insn_of(first + i);

        *avr_add(b, OP_NONE, 0, 0, 0) = insn;
    }
    if (calls)
    {
        b->term = TERM_JSYM;
        b->sym = insn_of(last)->sym;
    }
    else if (ends)
    {
        b->term = last->block->term;
        b->sym = last->block->sym;
        b->k = last->block->k;
        piece->framed = last->code->framed;
        piece->framesize = 0;
    }
    else
        b->term = TERM_RET;

    /* From the end, so that the indexes of earlier places stay right. */
    for (i = place_count - best.length; i >= 0; i--)
    {
        struct block* at = places[i].block;
        int from = places[i].index;

        if (i + best.length > limit || places[i].block != places[i + best.length - 1].block
            || (i != best.first && !same_sequence(i, best.first, best.length)))
            continue;
        limit = i;
        if (ends)
        {
            at->count = from;
            at->term = TERM_JSYM;
            at->sym = piece->name;
            continue;
        }
        for (j = 1; j < best.length; j++)
            avr_remove(at, from + 1);
        at->code[from].op = OP_CALL;
        at->code[from].d = at->code[from].d2 = 0;
        at->code[from].s = at->code[from].s2 = at->code[from].k = 0;
        at->code[from].sym = piece->name;
    }
    return piece;
}

/* Adds the new procedures to codes, which has room for max of them.  Returns
 * the new count. */
int avr_outline(struct code** codes, int count, int max)
{
    int serial = 0;
    int size = 0;
    int i, j, k;

    for (i = 0; i < count; i++)
        expose_frames(codes[i]);
    while (count < max)
    {
        struct code* piece;
        int middle;

        module = codes;
        module_count = count;
        /* A piece in the middle is within 4 KB of all of a small module. */
        near = (serial == 0 || size > 7500) ? 4 : 2;
        place_count = 0;
        for (i = 0; i < SAMPLES; i++)
            samples[i] = -1;
        for (i = 0; i < count; i++)
            for (j = 0; j < codes[i]->blocks.count; j++)
                for (k = 0; k <= codes[i]->blocks.item[j]->count; k++)
                    add_place(codes[i], codes[i]->blocks.item[j], k);

        size = 0;
        for (i = 0; i < place_count; i++)
            size += places[i].size;
        if (serial == 0 && near == 4 && size <= 7500)
        {
            /* Now that the size is known. */
            for (i = 0; i < place_count; i++)
            {
                struct insn* insn = insn_of(&places[i]);
                const char* sym = insn ? (insn->op == OP_CALL ? insn->sym : NULL)
                    : places[i].block->term == TERM_JSYM ? places[i].block->sym
                    : NULL;

                near = 2;
                if (sym)
                    places[i].size = transfer_size(sym);
            }
        }

        best.saving = MINSAVING - 1;
        for (i = 1; i <= MAXLENGTH; i++)
            search(i);
        if (best.saving < MINSAVING)
            break;
        tracef('Q', "Q: outline %d instructions, %d bytes saved\n",
            best.length, best.saving);
        piece = extract(serial++);

        /* In the middle, most of the module is in reach. */
        middle = count / 2;
        for (i = count; i > middle; i--)
            codes[i] = codes[i - 1];
        codes[middle] = piece;
        count++;
    }
    return count;
}

/* vim: set sw=4 ts=4 expandtab : */
