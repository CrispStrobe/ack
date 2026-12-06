#include "mcg.h"

/* Platform support for the Thumb (ARMv6-M) backend --- skeleton.
 *
 * mcg stack frames are laid out as (see doc/MCG-BACKEND-GUIDE.md §5):
 *
 * |    ...params...       <- ab = fp + 8
 * |       old FR
 * |       old FP
 * |  ---------------      <- fp (r7)
 * |      locals
 * |  ---------------
 * |      spills
 * |  ---------------      <- sp, rb
 * V  ...user area...
 *
 * st indexes up; lb indexes down.
 *
 * Because this skeleton allocates only volatile registers, saved_size is
 * always zero and the prologue is just: save fp/lr, build fp, carve the frame
 * out below it.  ARMv6-M has no "SUB SP, SP, #imm" instruction (only ADD SP,
 * #imm), so the frame is carved with  movs/rsbs/add sp, sp, r0, which is the
 * standard v6-M idiom.  Each step covers at most 255 bytes.
 */

static ARRAYOF(struct hreg) saved_regs;

void platform_calculate_offsets(void)
{
    int i;

    saved_regs.count = 0;
    for (i = 0; i < current_proc->usedregs.count; i++)
    {
        struct hreg* hreg = current_proc->usedregs.item[i];

        if (!(hreg->attrs & burm_volatile_ATTR) &&
            (hreg->attrs & burm_int_ATTR))
        {
            /* Pushing n registers puts the first one highest in memory. */
            hreg->offset = current_proc->saved_size;
            current_proc->saved_size += 4;
            array_append(&saved_regs, hreg);
        }
    }

    current_proc->fp_to_ab = 8;
    current_proc->fp_to_lb = 0;
    current_proc->fp_to_sb = -(current_proc->locals_size + current_proc->spills_size);
    current_proc->fp_to_rb = current_proc->fp_to_sb - current_proc->saved_size;
}

static void add_sub_sp(struct hop* hop, int amount)
{
    while (amount > 0)
    {
        int step = (amount > 255) ? 255 : amount;

        hop_add_insel(hop, "movs r0, #%d", step);
        hop_add_insel(hop, "rsbs r0, r0, #0");
        hop_add_insel(hop, "add sp, sp, r0");
        amount -= step;
    }
}

struct hop* platform_prologue(void)
{
    int frame = current_proc->saved_size + current_proc->spills_size +
        current_proc->locals_size;
    struct hop* hop = new_hop(current_proc->entry, NULL);
    int i;

    hop_add_insel(hop, "! locals_size = %d", current_proc->locals_size);
    hop_add_insel(hop, "! spills_size = %d", current_proc->spills_size);
    hop_add_insel(hop, "! saved_size = %d", current_proc->saved_size);
    hop_add_insel(hop, "! params @ fp+%d", current_proc->fp_to_ab);

    hop_add_insel(hop, "push {r7, lr}");
    hop_add_insel(hop, "add r7, sp, #0");
    add_sub_sp(hop, frame);

    /* Saved registers are pushed after the frame is carved, so the first one
     * ends up at fp_to_rb + saved_size - 4. */
    for (i = saved_regs.count - 1; i >= 0; i--)
    {
        struct hreg* hreg = saved_regs.item[i];
        hop_add_insel(hop, "push {%H}", hreg);
        (void) hreg->offset;
    }

    return hop;
}

struct hop* platform_epilogue(void)
{
    struct hop* hop = new_hop(current_proc->exit, NULL);
    int i;

    if (saved_regs.count)
        fatal("thumb: callee-saved registers are not implemented yet");

    for (i = saved_regs.count - 1; i >= 0; i--)
        hop_add_insel(hop, "pop {%H}", saved_regs.item[i]);

    hop_add_insel(hop, "mov sp, r7");
    hop_add_insel(hop, "pop {r7, pc}");

    return hop;
}

struct hop* platform_move(struct basicblock* bb, struct vreg* vreg,
    struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

    if ((src->attrs & TYPE_ATTRS) != (dest->attrs & TYPE_ATTRS))
    {
        /* Only int registers exist so far, so there is nothing to convert. */
        fatal("thumb: cannot move %s to %s", src->id, dest->id);
    }

    if (!src->is_stacked && !dest->is_stacked)
    {
        hop_add_insel(hop, "movs %H, %H", dest, src);
    }
    else if (!src->is_stacked && dest->is_stacked)
    {
        int offset = current_proc->fp_to_sb + dest->offset;

        /* sp is fp + fp_to_sb, so the spill slot is sp + dest->offset. */
        if ((offset < 0) || (offset > 124) || (offset & 3))
            fatal("thumb: spill offset %d not encodable (need 0..124, word aligned)",
                dest->offset);
        hop_add_insel(hop, "str %H, [sp, #%d]", src, dest->offset);
    }
    else if (src->is_stacked && !dest->is_stacked)
    {
        if ((src->offset < 0) || (src->offset > 124) || (src->offset & 3))
            fatal("thumb: spill offset %d not encodable (need 0..124, word aligned)",
                src->offset);
        hop_add_insel(hop, "ldr %H, [sp, #%d]", dest, src->offset);
    }
    else
        fatal("thumb: cannot move between two stack slots");

    return hop;
}

struct hop* platform_swap(struct basicblock* bb, struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

    assert(!src->is_stacked);
    assert(!dest->is_stacked);
    assert((src->attrs & TYPE_ATTRS) == (dest->attrs & TYPE_ATTRS));

    /* No free scratch register exists: use the stack. push src, push dest
     * leaves dest on top, so popping src then dest swaps them. */
    hop_add_insel(hop, "push {%H}", src);
    hop_add_insel(hop, "push {%H}", dest);
    hop_add_insel(hop, "pop {%H}", src);
    hop_add_insel(hop, "pop {%H}", dest);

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
