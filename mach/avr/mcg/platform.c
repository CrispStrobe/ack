#include "avr.h"

/* Platform support for the AVR (ATmega328P) backend.
 *
 * The frame as the generic code and the pseudo operations see it, relative to
 * the EM frame base (fp):
 *
 * |    ...arguments...   |    <- fp + 4 (fp_to_ab)
 * |    return address    |    <- fp + 2
 * |    old frame pointer |    <- fp
 * |--------------------- |    <- fp - locals_size
 * |       locals         |
 * |--------------------- |    <- fp - locals - spills (fp_to_sb)
 * |       spills         |
 *
 * lower.c chooses the real layout, the base register and the saved registers.
 * AVR SP points at the next free byte, one below the top byte of the stack.
 */

static int registersize(uint32_t attrs)
{
    switch (attrs & TYPE_ATTRS)
    {
        case burm_int_ATTR:
            return 2;
        case burm_long_ATTR:
            return 4;
        default:
            fatal("avr: no register class for type 0x%x", attrs & TYPE_ATTRS);
    }
    return 0;
}

void platform_calculate_offsets(void)
{
    /* Neither `pro' nor `end' gave a size. */
    if (current_proc->locals_size < 0)
        current_proc->locals_size = 0;
    /* The table repeats the 4, because it cannot see the %A fragment. */
    current_proc->fp_to_ab = 4;
    current_proc->fp_to_lb = 0;
    current_proc->fp_to_sb = -(current_proc->locals_size +
        current_proc->spills_size);
    current_proc->fp_to_rb = current_proc->fp_to_sb;
}

struct hop* platform_prologue(void)
{
    struct hop* hop = new_hop(current_proc->entry, NULL);
    int i;

    hop_add_insel(hop, "frame %d, %d", current_proc->locals_size,
        current_proc->spills_size);
    /* A register message promises that no pointer reaches the variable. */
    for (i = 0; i < current_proc->locals.count; i++)
    {
        struct local* local = current_proc->locals.item[i].right;

        if (local->is_register)
            hop_add_insel(hop, "private %d, %d",
                local->offset + (local->offset >= 0 ? current_proc->fp_to_ab : 0),
                local->size);
    }
    if (current_proc->has_volatile)
        hop_add_insel(hop, "volatile");
    for (i = 0; i < current_proc->volatiles.count; i++)
    {
        struct local* local = current_proc->volatiles.item[i];

        hop_add_insel(hop, "vlocal %d, %d",
            local->offset + (local->offset >= 0 ? current_proc->fp_to_ab : 0),
            local->size);
    }
    if (current_proc->save_all_registers)
        hop_add_insel(hop, "saveall");
    return hop;
}

struct hop* platform_epilogue(void)
{
    struct hop* hop = new_hop(current_proc->exit, NULL);

    hop_add_insel(hop, "leave");
    return hop;
}

/* Copies between registers and spill slots, as if all at once.  A stacked hreg
 * sits at fp + fp_to_sb + hreg->offset, which is not known yet, so a byte is
 * named by its hreg and index there. */

struct place
{
    struct hreg* slot; /* NULL for a register */
    int byte;          /* the register number, or the byte in the slot */
};

static struct place place_of(struct hreg* hreg, int byte)
{
    struct place place = { NULL, 0 };

    if (hreg->is_stacked)
    {
        place.slot = hreg;
        place.byte = byte;
    }
    else
        place.byte = atoi(hreg->brd->names[byte] + 1);
    return place;
}

static bool same_place(struct place a, struct place b)
{
    return a.slot == b.slot && a.byte == b.byte;
}

static void load_byte(struct hop* hop, int reg, struct place from)
{
    if (from.slot)
        hop_add_insel(hop, "ld1 r%d, fp, %S+%d", reg, from.slot, from.byte);
    else
        hop_add_insel(hop, "movb r%d, r%d", reg, from.byte);
}

struct hop* platform_moves(struct basicblock* bb, hreg_copies_t* copies)
{
    struct hop* hop = new_hop(bb, NULL);
    struct place* from = calloc(copies->count * 4, sizeof(*from));
    struct place* to = calloc(copies->count * 4, sizeof(*to));
    int count = 0;
    int i, j;

    for (i = 0; i < copies->count; i++)
    {
        struct hreg* src = copies->item[i].left;
        struct hreg* dest = copies->item[i].right;
        int size = registersize(dest->is_stacked ? src->attrs : dest->attrs);

        for (j = 0; j < size; j++)
        {
            from[count] = place_of(src, j);
            to[count++] = place_of(dest, j);
        }
    }

    while (count)
    {
        /* A byte that no other copy still has to read. */
        for (i = 0; i < count; i++)
        {
            for (j = 0; j < count; j++)
                if (j != i && same_place(from[j], to[i]))
                    break;
            if (j == count)
                break;
        }
        if (i == count)
        {
            /* A cycle: r0 stands in for one source, and the rest of this
             * cycle can go before another needs it. */
            struct place saved = from[0];
            struct place r0 = { NULL, 0 };

            load_byte(hop, 0, saved);
            for (j = 0; j < count; j++)
                if (same_place(from[j], saved))
                    from[j] = r0;
            continue;
        }

        if (!to[i].slot)
            load_byte(hop, to[i].byte, from[i]);
        else
        {
            int reg = from[i].byte;

            if (from[i].slot)
            {
                reg = 1;
                load_byte(hop, reg, from[i]);
            }
            hop_add_insel(hop, "st1 r%d, fp, %S+%d", reg, to[i].slot,
                to[i].byte);
        }
        count--;
        for (; i < count; i++)
        {
            from[i] = from[i + 1];
            to[i] = to[i + 1];
        }
    }
    free(from);
    free(to);
    return hop;
}

const char* platform_procedure_prefix(void)
{
    return NULL;
}

const char* platform_label(const char* label)
{
    /* Labels starting with . are internal, not exported, and don't need
     * mangling. */

    if (label[0] == '.')
        return label;

    /* The prefix keeps C names apart from instructions, registers and the
     * operand functions: `add`, `r1` and `lo8` are assembler tokens. */

    return aprintf("_%s", label);
}

/* ------------------------------------------------------------------ */
/* Code output                                                         */
/* ------------------------------------------------------------------ */

struct output
{
    const char* name;
    char* text;
};

static ARRAYOF(struct output) outputs;

#define MAXPRICE 5     /* loads and stores for a saved register */
#define MAXPIECES 1000 /* outlined sequences in one module */

void platform_emit_procedure(struct procedure* proc, char* text)
{
    struct output* output = calloc(1, sizeof(*output));

    tracef('P', "P: procedure %s\n%s\n", proc->name, text);
    output->name = platform_label(proc->name);
    output->text = strdup(text);
    array_append(&outputs, output);
}

/* All procedures and data are known, so calls and variables of this module can
 * be judged together. */
void platform_finish(void)
{
    ARRAYOF(struct code) codes = { 0 };
    int count;
    int i;

    for (i = 0; i < outputs.count; i++)
    {
        struct code* code = avr_expand(outputs.item[i]->name,
            outputs.item[i]->text);

        avr_verify(code, "post-expand");
        avr_simplify(code);
        avr_verify(code, "post-simplify");
        array_append(&codes, code);
    }
    while (avr_remove_dead_static(codes.item, codes.count))
        ;
    for (i = 0; i < codes.count; i++)
    {
        struct code* best = NULL;
        int price;

        /* Without the registers that must be saved, and with them. */
        for (price = 0; price <= MAXPRICE; price++)
        {
            struct code* code = avr_copy(codes.item[i]);

            if (!avr_use_registers(code, price) && price)
                continue;
            avr_simplify(code);
            avr_share_slots(code);
            avr_simplify(code);
            avr_verify(code, "pre-lower");
            code = avr_lower(code);
            avr_verify(code, "post-lower");
            if (!best || code->cost < best->cost)
                best = code;
        }
        codes.item[i] = best;
    }

    count = codes.count;
    if (count)
    {
        int max = count + MAXPIECES;

        codes.item = realloc(codes.item, max * sizeof(*codes.item));
        if (!codes.item)
            fatal("out of memory");
        count = avr_outline(codes.item, count, max);
        for (i = 0; i < count; i++)
            avr_verify(codes.item[i], "post-outline");
    }
    avr_print(codes.item, count);
}

/* vim: set sw=4 ts=4 expandtab : */
