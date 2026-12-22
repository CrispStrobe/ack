#include "mcg.h"

/* Platform support for the AVR (ATmega328P) backend.
 *
 * The frame layout follows mach/mips and mach/powerpc, because that is what
 * the generic code's local offsets assume: Y (r28:r29) points just above the
 * frame, locals live below it at Y + a negative offset, spills below the
 * locals, saved registers at the bottom.
 *
 * |    ...arguments...   |    <- Y + 4 (fp_to_ab)
 * |    return address    |    <- Y + 2
 * |    old frame pointer |    <- Y
 * |--------------------- |    <- Y - locals_size
 * |       locals         |
 * |--------------------- |    <- Y - locals - spills = SP
 * |       spills         |
 * |--------------------- |    <- Y - locals - spills - saved
 * |    saved regs        |
 * |--------------------- |    <- Y - frame, the bottom
 *
 * AVR SP points at the next free byte. Y points one byte above the hardware
 * SP after saving the frame pointer, so a push cannot overwrite a local.
 *
 * The prologue saves the nonvolatile registers used by each procedure.
 * r0:r1 and Z (r30:r31) are scratch, and Y is the frame pointer.
 */

static ARRAYOF(struct hreg) saved_regs;

static const char* regbyte[4] = { "%0H", "%1H", "%2H", "%3H" };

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

/* Load Z with Y + offset.  Offsets are negative for everything below the
 * frame pointer; subi/sbci add the two's complement either way. */
static void emit_frame_address(struct hop* hop, int offset)
{
    int lo = (-offset) & 0xff;
    int hi = ((-offset) >> 8) & 0xff;

    hop_add_insel(hop, "movw r30, r28");
    if (offset)
    {
        hop_add_insel(hop, "subi r30, %d", lo);
        hop_add_insel(hop, "sbci r31, %d", hi);
    }
}

/* Store the bytes of `hreg' at Z, incrementing after each but the last. */
/* Allocator moves are emitted before the final spill layout is known. */
static void emit_spill_address(struct hop* hop, struct hreg* slot)
{
    hop_add_insel(hop, "movw r30, r28");
    hop_add_insel(hop, "subi r30, lo8(0-%S)", slot);
    hop_add_insel(hop, "sbci r31, hi8(0-%S)", slot);
}

static void emit_store_reg(struct hop* hop, struct hreg* hreg, int size)
{
    int i;

    for (i = 0; i < size; i++)
        hop_add_insel(hop, aprintf("st Z%s, %s", i + 1 == size ? "" : "+",
            regbyte[i]), hreg);
}

static void emit_load_reg(struct hop* hop, struct hreg* hreg, int size)
{
    int i;

    for (i = 0; i < size; i++)
        hop_add_insel(hop, aprintf("ld %s, Z%s", regbyte[i],
            i + 1 == size ? "" : "+"), hreg);
}

void platform_calculate_offsets(void)
{
    int i;

    saved_regs.count = 0;
    for (i = 0; i < current_proc->usedregs.count; i++)
    {
        struct hreg* hreg = current_proc->usedregs.item[i];

        if (!(hreg->attrs & burm_volatile_ATTR))
        {
            hreg->offset = current_proc->saved_size;
            current_proc->saved_size += registersize(hreg->attrs);
            array_append(&saved_regs, hreg);
        }
    }

    /* The parameter base is fixed: only the frame pointer and the return
     * address sit between Y and the first parameter.  The table hardcodes the
     * same 4, because it cannot see the %A fragment. */
    current_proc->fp_to_ab = 4;
    current_proc->fp_to_lb = 0;
    current_proc->fp_to_sb = -(current_proc->locals_size +
        current_proc->spills_size);
    current_proc->fp_to_rb = current_proc->fp_to_sb -
        current_proc->saved_size;
}

struct hop* platform_prologue(void)
{
    int frame = current_proc->locals_size + current_proc->spills_size +
        current_proc->saved_size;
    struct hop* hop = new_hop(current_proc->entry, NULL);
    int i;

    hop_add_insel(hop, "! locals_size = %d", current_proc->locals_size);
    hop_add_insel(hop, "! spills_size = %d", current_proc->spills_size);
    hop_add_insel(hop, "! saved_size = %d", current_proc->saved_size);
    hop_add_insel(hop, "! params @ Y+%d", current_proc->fp_to_ab);

    /* Y marks the top of the frame: push the caller's frame pointer, load the
     * stack pointer into Y, then carve the frame out of SP (X is scratch). */

    hop_add_insel(hop, "push r29");
    hop_add_insel(hop, "push r28");
    hop_add_insel(hop, "in r28, 0x3d");
    hop_add_insel(hop, "in r29, 0x3e");
    hop_add_insel(hop, "adiw r28, 1");
    if (frame)
    {
        hop_add_insel(hop, "in r30, 0x3d");
        hop_add_insel(hop, "in r31, 0x3e");
        hop_add_insel(hop, "subi r30, %d", frame & 0xff);
        hop_add_insel(hop, "sbci r31, %d", (frame >> 8) & 0xff);
        hop_add_insel(hop, "in r0, 0x3f");
        hop_add_insel(hop, "cli");
        hop_add_insel(hop, "out 0x3e, r31");
        hop_add_insel(hop, "out 0x3d, r30");
        hop_add_insel(hop, "out 0x3f, r0");
    }

    for (i = 0; i < saved_regs.count; i++)
    {
        struct hreg* hreg = saved_regs.item[i];

        emit_frame_address(hop, current_proc->fp_to_rb + hreg->offset);
        emit_store_reg(hop, hreg, registersize(hreg->attrs));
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

        emit_frame_address(hop, current_proc->fp_to_rb + hreg->offset);
        emit_load_reg(hop, hreg, registersize(hreg->attrs));
    }

    /* The hardware SP points one byte below the saved frame pointer. */
    hop_add_insel(hop, "in r0, 0x3f");
    hop_add_insel(hop, "cli");
    hop_add_insel(hop, "movw r30, r28");
    hop_add_insel(hop, "sbiw r30, 1");
    hop_add_insel(hop, "out 0x3e, r31");
    hop_add_insel(hop, "out 0x3d, r30");
    hop_add_insel(hop, "out 0x3f, r0");
    hop_add_insel(hop, "pop r28");
    hop_add_insel(hop, "pop r29");
    hop_add_insel(hop, "ret");

    return hop;
}

/* Move one value between registers, a spill slot, or a spill slot and a
 * register.  A stacked hreg sits at Y + fp_to_sb + hreg->offset. */

struct hop* platform_move(struct basicblock* bb, struct vreg* vreg,
    struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);
    int size;
    int i;

    if ((src->attrs & TYPE_ATTRS) != (dest->attrs & TYPE_ATTRS))
        fatal("avr: cannot move %s to %s (different classes)",
            src->id, dest->id);

    size = registersize(src->attrs);

    if (!src->is_stacked && !dest->is_stacked)
    {
        for (i = 0; i < size; i++)
            hop_add_insel(hop, aprintf("mov %s, %s", regbyte[i], regbyte[i]),
                dest, src);
    }
    else if (!src->is_stacked && dest->is_stacked)
    {
        emit_spill_address(hop, dest);
        emit_store_reg(hop, src, size);
    }
    else if (src->is_stacked && !dest->is_stacked)
    {
        emit_spill_address(hop, src);
        emit_load_reg(hop, dest, size);
    }
    else
    {
        /* Between two spill slots: copy through the scratch registers. */

        static const char* tmp[4] = { "r0", "r1", "r10", "r11" };

        emit_spill_address(hop, src);
        for (i = 0; i < size; i++)
            hop_add_insel(hop, "ld %s, Z+", tmp[i]);
        emit_spill_address(hop, dest);
        for (i = 0; i < size; i++)
            hop_add_insel(hop, "st Z+, %s", tmp[i]);
    }

    return hop;
}

/* A cycle in the register allocator: park both values in scratch registers
 * and write them back. */

struct hop* platform_swap(struct basicblock* bb, struct hreg* src,
    struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);
    static const char* tmp1[4] = { "r0", "r1", "r10", "r11" };
    static const char* tmp2[4] = { "r12", "r13", "r14", "r15" };
    int size;
    int i;

    assert((src->attrs & TYPE_ATTRS) == (dest->attrs & TYPE_ATTRS));
    size = registersize(src->attrs);

    /* tmp1 = src */

    if (src->is_stacked)
    {
        emit_spill_address(hop, src);
        for (i = 0; i < size; i++)
            hop_add_insel(hop, "ld %s, Z+", tmp1[i]);
    }
    else
    {
        for (i = 0; i < size; i++)
            hop_add_insel(hop, aprintf("mov %s, %s", tmp1[i], regbyte[i]), src);
    }

    /* tmp2 = dest */

    if (dest->is_stacked)
    {
        emit_spill_address(hop, dest);
        for (i = 0; i < size; i++)
            hop_add_insel(hop, "ld %s, Z+", tmp2[i]);
    }
    else
    {
        for (i = 0; i < size; i++)
            hop_add_insel(hop, aprintf("mov %s, %s", tmp2[i], regbyte[i]), dest);
    }

    /* src = tmp2 */

    if (src->is_stacked)
    {
        emit_spill_address(hop, src);
        for (i = 0; i < size; i++)
            hop_add_insel(hop, "st Z+, %s", tmp2[i]);
    }
    else
    {
        for (i = 0; i < size; i++)
            hop_add_insel(hop, aprintf("mov %s, %s", regbyte[i], tmp2[i]),
                src);
    }

    /* dest = tmp1 */

    if (dest->is_stacked)
    {
        emit_spill_address(hop, dest);
        for (i = 0; i < size; i++)
            hop_add_insel(hop, "st Z+, %s", tmp1[i]);
    }
    else
    {
        for (i = 0; i < size; i++)
            hop_add_insel(hop, aprintf("mov %s, %s", regbyte[i], tmp1[i]),
                dest);
    }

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

/* vim: set sw=4 ts=4 expandtab : */
