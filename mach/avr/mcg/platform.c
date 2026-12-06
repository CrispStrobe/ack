#include "mcg.h"

/* Platform support for the AVR (ATmega328P) backend --- skeleton.
 *
 * See doc/AVR-FEASIBILITY.md.  The frame layout differs from the mips and
 * powerpc backends in one important respect: AVR load/store displacements
 * (LDD/STD) are unsigned 6-bit numbers off Y.  So instead of putting fp at
 * the old frame pointer and addressing everything with negative offsets, Y
 * points at the *bottom* of the frame (the same convention avr-gcc uses):
 *
 * |    ...params...       <- Y + fp_to_ab   (= frame + 4)
 * |    return address (2)
 * |    old frame pointer (2)                  <- the caller's "fp"
 * |  ---------------      <- Y + frame
 * |      locals
 * |  ---------------      <- Y + fp_to_lb    (= saved + spills)
 * |      spills
 * |  ---------------      <- Y + fp_to_sb    (= saved)
 * |     saved regs
 * |  ---------------      <- Y, also sp
 *
 * Every offset mcg asks for is therefore a non-negative byte displacement
 * from Y, which is exactly what LDD/STD and the AB/LB/ST relocations give.
 * st indexes up; lb indexes down.
 *
 * Registers: Y = r28:r29 is the frame pointer.  r18..r25 are the allocatable
 * pairs (see the table); r0/r1 are the ABI's scratch/zero registers and are
 * not in the table.  The skeleton allocates only volatile registers, so
 * saved_size is always zero.
 */

static ARRAYOF(struct hreg) saved_regs;

static int fits_y_displacement(int offset)
{
    return offset >= 0 && offset <= 63;
}

void platform_calculate_offsets(void)
{
    int i;
    int frame;

    saved_regs.count = 0;
    for (i = 0; i < current_proc->usedregs.count; i++)
    {
        struct hreg* hreg = current_proc->usedregs.item[i];

        if (!(hreg->attrs & burm_volatile_ATTR) && (hreg->attrs & burm_int_ATTR))
        {
            /* One int-class hreg is a byte pair on this target. */
            hreg->offset = current_proc->saved_size;
            current_proc->saved_size += 2;
            array_append(&saved_regs, hreg);
        }
    }

    frame = current_proc->saved_size + current_proc->spills_size +
        current_proc->locals_size;

    current_proc->fp_to_ab = frame + 4; /* frame, old fp (2), ret addr (2) */
    current_proc->fp_to_lb = current_proc->saved_size + current_proc->spills_size;
    current_proc->fp_to_sb = current_proc->saved_size;
    current_proc->fp_to_rb = 0;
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
    hop_add_insel(hop, "! params @ Y+%d", current_proc->fp_to_ab);

    /* Save the caller's frame pointer and build ours at the bottom of the
     * new frame.  Interrupts are masked while the two halves of SP are
     * written, exactly like avr-gcc's prologue. */

    hop_add_insel(hop, "push r28");
    hop_add_insel(hop, "push r29");
    hop_add_insel(hop, "in r28, 0x3d");
    hop_add_insel(hop, "in r29, 0x3e");
    if (frame)
        hop_add_insel(hop, "sbiw r28, %d", frame);
    hop_add_insel(hop, "in r0, 0x3f");
    hop_add_insel(hop, "cli");
    hop_add_insel(hop, "out 0x3e, r29");
    hop_add_insel(hop, "out 0x3f, r0");
    hop_add_insel(hop, "out 0x3d, r28");

    /* Saved registers are pushed after the frame is carved, so they live
     * between Y and the first spill slot. */

    for (i = saved_regs.count - 1; i >= 0; i--)
    {
        struct hreg* hreg = saved_regs.item[i];
        hop_add_insel(hop, "push %0H", hreg);
        hop_add_insel(hop, "push %1H", hreg);
    }

    return hop;
}

struct hop* platform_epilogue(void)
{
    struct hop* hop = new_hop(current_proc->exit, NULL);
    int i;

    for (i = 0; i < saved_regs.count; i++)
    {
        hop_add_insel(hop, "pop %1H", saved_regs.item[i]);
        hop_add_insel(hop, "pop %0H", saved_regs.item[i]);
    }

    hop_add_insel(hop, "out 0x3d, r28");
    hop_add_insel(hop, "out 0x3e, r29");
    hop_add_insel(hop, "pop r29");
    hop_add_insel(hop, "pop r28");
    hop_add_insel(hop, "ret");

    return hop;
}

struct hop* platform_move(struct basicblock* bb, struct vreg* vreg,
    struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

    if ((src->attrs & TYPE_ATTRS) != (dest->attrs & TYPE_ATTRS))
        fatal("avr: cannot move %s to %s (only int-class registers exist)",
            src->id, dest->id);

    if (!src->is_stacked && !dest->is_stacked)
    {
        hop_add_insel(hop, "mov %0H, %0H", dest, src);
        hop_add_insel(hop, "mov %1H, %1H", dest, src);
    }
    else if (!src->is_stacked && dest->is_stacked)
    {
        int offset = current_proc->fp_to_sb + dest->offset;

        if (!fits_y_displacement(offset) || !fits_y_displacement(offset + 1))
            fatal("avr: spill offset %d not encodable in a Y displacement", offset);
        hop_add_insel(hop, "std Y+%S, %0H", dest, src);
        hop_add_insel(hop, "std Y+%S, %1H", dest, src);
    }
    else if (src->is_stacked && !dest->is_stacked)
    {
        int offset = current_proc->fp_to_sb + src->offset;

        if (!fits_y_displacement(offset) || !fits_y_displacement(offset + 1))
            fatal("avr: spill offset %d not encodable in a Y displacement", offset);
        hop_add_insel(hop, "ldd %0H, Y+%S", dest, src);
        hop_add_insel(hop, "ldd %1H, Y+%S", dest, src);
    }
    else
        fatal("avr: cannot move between two stack slots");

    return hop;
}

struct hop* platform_swap(struct basicblock* bb, struct hreg* src,
    struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

    assert(!src->is_stacked);
    assert(!dest->is_stacked);
    assert((src->attrs & TYPE_ATTRS) == (dest->attrs & TYPE_ATTRS));

    /* r16:r17 is the ABI's call-used scratch pair and is not allocatable. */
    hop_add_insel(hop, "mov r16, %0H", src);
    hop_add_insel(hop, "mov r17, %1H", src);
    hop_add_insel(hop, "mov %0H, %0H", src, dest);
    hop_add_insel(hop, "mov %1H, %1H", src, dest);
    hop_add_insel(hop, "mov %0H, r16", dest);
    hop_add_insel(hop, "mov %1H, r17", dest);

    return hop;
}

const char* platform_label(const char* label)
{
    /* Labels starting with . are internal, not exported, and don't need
     * mangling. */

    if (label[0] == '.')
        return label;

    return aprintf("%s", label);
}

/* vim: set sw=4 ts=4 expandtab : */
