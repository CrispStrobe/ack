#include "mcg.h"

/* Platform support for the Thumb (ARMv6-M) backend.
 *
 * mcg stack frames are laid out as (see doc/MCG-BACKEND-GUIDE.md §5):
 *
 * |    ...params...       <- ab = fp + 8
 * |       old FR          <- fp + 4
 * |       old FP          <- fp + 0
 * |      locals           |
 * |      spills           <- sb = -(locals + spills)
 * |     saved regs        <- rb = sb - saved_size   (== sp)
 * V  ...user area...
 *
 * st indexes up, lb indexes down; sp == fp + fp_to_rb.
 *
 * ARMv6-M has only 16-bit addressing in Thumb state: a low register plus a
 * *non-negative* word-scaled immediate of at most 124 (31 words).  Every
 * frame access below fp is therefore turned into an address in r6 by
 * subtracting the distance from fp.  r6 and r5 are the platform's scratch
 * registers: they are not declared in mach/thumb/mcg/table, so the register
 * allocator never uses them.
 *
 *   mov  r6, r7          fp into the scratch
 *   ldr  r5, =N          N is the (positive) distance below fp
 *   subs r6, r6, r5
 *   ldr/str  rX, [r6]
 *
 * `%S` is negative (fp_to_sb + slot) and `=-%S` turns it into that positive
 * distance; the assembler places the literal with .ltorg, which the table
 * emits at every block end.
 *
 * The frame is carved with `sub sp, #imm` in steps of at most 508 bytes (the
 * immediate is 7 bits, word scaled); ARMv6-M has no `sub sp, sp, Rm`.
 *
 * r4 and r5 are callee-saved and are saved in the fixed area between the
 * spills and sp.  (r5 is only used as scratch where a saved r5 is not live.)
 */


/* A literal used by the frame code is flushed into the pool immediately: the
 * assembler places pool words at `.ltorg`, and a long straight-line block
 * would otherwise be more than the 1020 bytes an `ldr rd, =expr` can reach.
 * `b 1f` steps over the word, so control never falls into it.  The table's
 * own pool rule (values at block ends) is unaffected: `.ltorg` flushes
 * whatever is pending. */

static void emit_pool_barrier(struct hop* hop)
{
    hop_add_insel(hop, "b 1f");
    hop_add_insel(hop, ".ltorg");
    hop_add_insel(hop, "1:");
}

static ARRAYOF(struct hreg) saved_regs;

void platform_calculate_offsets(void)
{
    int i;

    saved_regs.count = 0;
    for (i = 0; i < current_proc->usedregs.count; i++)
    {
        struct hreg* hreg = current_proc->usedregs.item[i];

        if (hreg->attrs & burm_volatile_ATTR)
            continue;
        if (hreg->attrs & (burm_long_ATTR | burm_double_ATTR))
        {
            /* An 8-byte register pair: two words, saved together. */
            hreg->offset = current_proc->saved_size;
            current_proc->saved_size += 8;
            array_append(&saved_regs, hreg);
        }
        else if (hreg->attrs & (burm_int_ATTR | burm_float_ATTR))
        {
            hreg->offset = current_proc->saved_size;
            current_proc->saved_size += 4;
            array_append(&saved_regs, hreg);
        }
    }

    current_proc->fp_to_ab = 8;
    current_proc->fp_to_lb = 0;
    current_proc->fp_to_sb = -(current_proc->locals_size
        + current_proc->spills_size);
    current_proc->fp_to_rb = current_proc->fp_to_sb - current_proc->saved_size;
}

/* The frame is carved with `sub sp, #imm` in steps of at most 508 bytes. */
static void carve_frame(struct hop* hop, int amount)
{
    amount = (amount + 3) & ~3;
    while (amount > 0)
    {
        int step = (amount > 508) ? 508 : amount;

        hop_add_insel(hop, "sub sp, #%d", step);
        amount -= step;
    }
}

struct hop* platform_prologue(void)
{
    int frame = current_proc->saved_size + current_proc->spills_size
        + current_proc->locals_size;
    struct hop* hop = new_hop(current_proc->entry, NULL);
    int i;

    hop_add_insel(hop, "! locals_size = %d", current_proc->locals_size);
    hop_add_insel(hop, "! spills_size = %d", current_proc->spills_size);
    hop_add_insel(hop, "! saved_size = %d", current_proc->saved_size);
    hop_add_insel(hop, "! params @ fp+%d", current_proc->fp_to_ab);

    hop_add_insel(hop, "push {r7, lr}");
    hop_add_insel(hop, "add r7, sp, #0");
    carve_frame(hop, frame);

    /* Saved registers live at sp + offset (the bottom of the frame). */
    for (i = 0; i < saved_regs.count; i++)
    {
        struct hreg* hreg = saved_regs.item[i];

        if (hreg->offset <= 124 && !(hreg->offset & 3))
        {
            hop_add_insel(hop, "str %H, [sp, #%d]", hreg, hreg->offset);
            if (hreg->attrs & (burm_long_ATTR | burm_double_ATTR))
                hop_add_insel(hop, "str %1H, [sp, #%d]", hreg,
                    hreg->offset + 4);
        }
        else
        {
            hop_add_insel(hop, "mov r6, sp");
            hop_add_insel(hop, "push {r5}");
            hop_add_insel(hop, "ldr r5, =%d", hreg->offset);
            hop_add_insel(hop, "adds r6, r6, r5");
            hop_add_insel(hop, "pop {r5}");
            hop_add_insel(hop, "str %H, [r6]", hreg);
            if (hreg->attrs & (burm_long_ATTR | burm_double_ATTR))
                hop_add_insel(hop, "str %1H, [r6, #4]", hreg);
        }
    }

    return hop;
}

struct hop* platform_epilogue(void)
{
    struct hop* hop = new_hop(current_proc->exit, NULL);
    int i;

    for (i = 0; i < saved_regs.count; i++)
    {
        struct hreg* hreg = saved_regs.item[i];

        if (hreg->offset <= 124 && !(hreg->offset & 3))
        {
            hop_add_insel(hop, "ldr %H, [sp, #%d]", hreg, hreg->offset);
            if (hreg->attrs & (burm_long_ATTR | burm_double_ATTR))
                hop_add_insel(hop, "ldr %1H, [sp, #%d]", hreg,
                    hreg->offset + 4);
        }
        else
        {
            hop_add_insel(hop, "mov r6, sp");
            hop_add_insel(hop, "push {r5}");
            hop_add_insel(hop, "ldr r5, =%d", hreg->offset);
            hop_add_insel(hop, "adds r6, r6, r5");
            hop_add_insel(hop, "pop {r5}");
            hop_add_insel(hop, "ldr %H, [r6]", hreg);
            if (hreg->attrs & (burm_long_ATTR | burm_double_ATTR))
                hop_add_insel(hop, "ldr %1H, [r6, #4]", hreg);
        }
    }

    hop_add_insel(hop, "mov sp, r7");
    hop_add_insel(hop, "pop {r7, pc}");

    return hop;
}

struct hop* platform_move(struct basicblock* bb, struct vreg* vreg,
    struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);
    uint32_t type = src->attrs & TYPE_ATTRS;
    int words;

    if (type != (dest->attrs & TYPE_ATTRS))
        fatal("thumb: cannot move %%%d from %s to %s (different classes)",
            vreg->id, src->id, dest->id);

    switch (type)
    {
        case burm_int_ATTR:
        case burm_float_ATTR:
            words = 1;
            break;

        case burm_long_ATTR:
        case burm_double_ATTR:
            words = 2;
            break;

        default:
            fatal("thumb: cannot move %%%d from %s to %s (class 0x%x)",
                vreg->id, src->id, dest->id, type);
    }

    if (!src->is_stacked && !dest->is_stacked)
    {
        hop_add_insel(hop, "movs %H, %H", dest, src);
        if (words == 2)
            hop_add_insel(hop, "movs %1H, %1H", dest, src);
    }
    else if (!src->is_stacked && dest->is_stacked)
    {
        /* The slot is at fp + %S, and %S is negative, so -%S is the
         * positive distance below fp.  %S is an insel: it is rendered when
         * the hop is, long after frame layout has run.  r5 is allocatable,
         * so it is saved around the use. */
        hop_add_insel(hop, "push {r5}");
        hop_add_insel(hop, "mov r6, r7");
        hop_add_insel(hop, "ldr r5, =-%S", dest, dest);
        emit_pool_barrier(hop);
        hop_add_insel(hop, "subs r6, r6, r5");
        hop_add_insel(hop, "pop {r5}");
        hop_add_insel(hop, "str %H, [r6]", src);
        if (words == 2)
            hop_add_insel(hop, "str %1H, [r6, #4]", src, src);
    }
    else if (src->is_stacked && !dest->is_stacked)
    {
        hop_add_insel(hop, "push {r5}");
        hop_add_insel(hop, "mov r6, r7");
        hop_add_insel(hop, "ldr r5, =-%S", src, src);
        emit_pool_barrier(hop);
        hop_add_insel(hop, "subs r6, r6, r5");
        hop_add_insel(hop, "pop {r5}");
        hop_add_insel(hop, "ldr %H, [r6]", dest);
        if (words == 2)
            hop_add_insel(hop, "ldr %1H, [r6, #4]", dest, dest);
    }
    else
    {
        /* Both sides are memory slots.  Only two registers are free (r5,
         * r6), so the destination address goes into r6 while the whole
         * callee-saved r4 is borrowed to hold the source address. */
        hop_add_insel(hop, "push {r4, r5}");
        hop_add_insel(hop, "mov r6, r7");
        hop_add_insel(hop, "ldr r5, =-%S", src, src);
        emit_pool_barrier(hop);
        hop_add_insel(hop, "subs r6, r6, r5 ! r6 = source");
        hop_add_insel(hop, "mov r4, r7");
        hop_add_insel(hop, "ldr r5, =-%S", dest, dest);
        emit_pool_barrier(hop);
        hop_add_insel(hop, "subs r4, r4, r5 ! r4 = destination");
        hop_add_insel(hop, "ldr r5, [r6]");
        hop_add_insel(hop, "str r5, [r4]");
        if (words == 2)
        {
            hop_add_insel(hop, "ldr r5, [r6, #4]");
            hop_add_insel(hop, "str r5, [r4, #4]");
        }
        hop_add_insel(hop, "pop {r4, r5}");
    }

    return hop;
}

struct hop* platform_swap(struct basicblock* bb, struct hreg* src,
    struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

    assert((src->attrs & TYPE_ATTRS) == (dest->attrs & TYPE_ATTRS));

    if (src->is_stacked || dest->is_stacked)
        fatal("thumb: cannot swap a stacked register yet");

    /* No free register: push src, push dest leaves dest on top, so popping
     * src then dest swaps them. */
    hop_add_insel(hop, "push {%H}", src);
    hop_add_insel(hop, "push {%H}", dest);
    hop_add_insel(hop, "pop {%H}", src);
    hop_add_insel(hop, "pop {%H}", dest);
    if (src->attrs & (burm_long_ATTR | burm_double_ATTR))
    {
        hop_add_insel(hop, "push {%1H}", src);
        hop_add_insel(hop, "push {%1H}", dest);
        hop_add_insel(hop, "pop {%1H}", src);
        hop_add_insel(hop, "pop {%1H}", dest);
    }

    return hop;
}

/* One word of a value: in a register (its name), or in a spill slot. While a
 * cycle is resolved, lr holds one word; the prologue has saved it. */
struct place
{
    const char* reg;
    struct hreg* slot;
    int word;
};

static struct place place_of(struct hreg* hreg, int word)
{
    struct place place = { NULL, NULL, word };

    if (hreg->is_stacked)
        place.slot = hreg;
    else
        place.reg = hreg->brd->names[word];
    return place;
}

static bool same_place(struct place a, struct place b)
{
    if (a.reg && b.reg)
        return strcmp(a.reg, b.reg) == 0;
    return !a.reg && !b.reg && a.slot == b.slot && a.word == b.word;
}

/* r6 = the address of a slot; %S is known when the hop is written */
static void slot_address(struct hop* hop, struct hreg* slot, struct hreg** in_r6)
{
    if (*in_r6 == slot)
        return;
    hop_add_insel(hop, "ldr r6, =%S", slot);
    emit_pool_barrier(hop);
    hop_add_insel(hop, "adds r6, r6, r7");
    *in_r6 = slot;
}

/* All copies at once, a word at a time: an int and a pair that contains its
 * register can change places. */
struct hop* platform_moves(struct basicblock* bb, hreg_copies_t* copies)
{
    struct hop* hop = new_hop(bb, NULL);
    struct place* from = calloc(copies->count * 2, sizeof(*from));
    struct place* to = calloc(copies->count * 2, sizeof(*to));
    struct hreg* in_r6 = NULL;
    int count = 0;
    int i, j;

    for (i = 0; i < copies->count; i++)
    {
        struct hreg* src = copies->item[i].left;
        struct hreg* dest = copies->item[i].right;
        uint32_t type = (dest->is_stacked ? src->attrs : dest->attrs) & TYPE_ATTRS;
        int words = (type & (burm_long_ATTR | burm_double_ATTR)) ? 2 : 1;

        for (j = 0; j < words; j++)
        {
            struct place pfrom = place_of(src, j);
            struct place pto = place_of(dest, j);

            if (same_place(pfrom, pto))
                continue;
            from[count] = pfrom;
            to[count++] = pto;
        }
    }

    while (count)
    {
        struct place src, dest;

        /* A word that no other copy still has to read. */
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
            /* Only cycles are left: lr stands in for one source, and the
             * rest of its cycle can go before another one needs it. */
            struct place saved = from[0];
            struct place lr = { "lr", NULL, 0 };

            if (saved.reg)
                hop_add_insel(hop, "mov lr, %s", saved.reg);
            else
            {
                slot_address(hop, saved.slot, &in_r6);
                hop_add_insel(hop, "ldr r6, [r6, #%d]", saved.word * 4);
                hop_add_insel(hop, "mov lr, r6");
                in_r6 = NULL;
            }
            for (j = 0; j < count; j++)
                if (same_place(from[j], saved))
                    from[j] = lr;
            continue;
        }

        src = from[i];
        dest = to[i];
        if (src.reg && dest.reg)
            hop_add_insel(hop, "mov %s, %s", dest.reg, src.reg);
        else if (dest.reg)
        {
            slot_address(hop, src.slot, &in_r6);
            hop_add_insel(hop, "ldr %s, [r6, #%d]", dest.reg, src.word * 4);
        }
        else if (src.reg && strcmp(src.reg, "lr") != 0)
        {
            slot_address(hop, dest.slot, &in_r6);
            hop_add_insel(hop, "str %s, [r6, #%d]", src.reg, dest.word * 4);
        }
        else
        {
            /* No register is free for the word itself. */
            const char* via = src.reg;

            if (!via)
            {
                slot_address(hop, src.slot, &in_r6);
                hop_add_insel(hop, "ldr r6, [r6, #%d]", src.word * 4);
                hop_add_insel(hop, "mov r12, r6");
                in_r6 = NULL;
                via = "r12";
            }
            slot_address(hop, dest.slot, &in_r6);
            hop_add_insel(hop, "push {r5}");
            hop_add_insel(hop, "mov r5, %s", via);
            hop_add_insel(hop, "str r5, [r6, #%d]", dest.word * 4);
            hop_add_insel(hop, "pop {r5}");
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

const char* platform_label(const char* label)
{
    /* Labels starting with . are internal, not exported, and don't need
     * mangling. */

    if (label[0] == '.')
        return label;

    return aprintf("_%s", label);
}

/* Mark every procedure as a Thumb function (`.thumb_func` in mach/thumb/as):
 * its symbol value then carries the Thumb state bit, so an address taken as
 * data -- a function pointer, the vector table -- works with blx/bx. */
const char* platform_procedure_prefix(void)
{
    return ".thumb_func";
}

/* vim: set sw=4 ts=4 expandtab : */
