#include "mcg.h"

/* mcg stack frames are laid out as:
 *
 * |    ...params...
 * |  --------------- <- ab
 * |       old FR
 * |       old FP
 * |  --------------- <- fp (a.k.a. lb) 
 * |      locals
 * |  ---------------
 * |      spills
 * |  --------------- <- sb
 * |     saved regs
 * |  --------------- <- sp, rb
 * V  ...user area...
 *
 * st indexes up; lb indexes down.
 *
 * Note that [fp] == old_fp and ab == fp + 8.
 */

static ARRAYOF(struct hreg) saved_regs;

/* MIPS memory operations have a signed 16-bit displacement.  Large frames
 * need an address in a scratch register instead.  r2 is not allocated by the
 * MCG register allocator; it is only used as a short-lived address base here. */

static int fits_signed16(int offset)
{
    return offset >= -32768 && offset <= 32767;
}

static void add_fp_access(struct hop* hop, const char* op, struct hreg* reg,
    int index, int offset)
{
    if (fits_signed16(offset))
    {
        hop_add_insel(hop, aprintf("%s %%%dH, %d(fp)", op, index, offset), reg);
        return;
    }

    hop_add_insel(hop, "li r2, %d", offset);
    hop_add_insel(hop, "addu r2, fp, r2");
    hop_add_insel(hop, aprintf("%s %%%dH, 0(r2)", op, index), reg);
}

static void add_fp_reg_access(struct hop* hop, const char* op, int offset)
{
    if (fits_signed16(offset))
    {
        hop_add_insel(hop, "%s, %d(fp)", op, offset);
        return;
    }

    hop_add_insel(hop, "li r2, %d", offset);
    hop_add_insel(hop, "addu r2, fp, r2");
    hop_add_insel(hop, "%s, 0(r2)", op);
}

void platform_calculate_offsets(void)
{
    int i;

    saved_regs.count = 0;
    for (i=0; i<current_proc->usedregs.count; i++)
    {
        struct hreg* hreg = current_proc->usedregs.item[i];

        if (!(hreg->attrs & burm_volatile_ATTR) &&
            ((hreg->attrs & burm_long_ATTR) || (hreg->attrs & burm_double_ATTR)))
        {
            hreg->offset = current_proc->saved_size;
            current_proc->saved_size += 8;
            array_append(&saved_regs, hreg);
        }
    }
    for (i=0; i<current_proc->usedregs.count; i++)
    {
        struct hreg* hreg = current_proc->usedregs.item[i];

        if (!(hreg->attrs & burm_volatile_ATTR) &&
            ((hreg->attrs & burm_int_ATTR) || (hreg->attrs & burm_float_ATTR)))
        {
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

struct hop* platform_prologue(void)
{
    int i;
    int spoffset = current_proc->saved_size + current_proc->spills_size +
        current_proc->locals_size;
	struct hop* hop = new_hop(current_proc->entry, NULL);

    hop_add_insel(hop, "! locals_size = %d", current_proc->locals_size);
    hop_add_insel(hop, "! spills_size = %d", current_proc->spills_size);
    hop_add_insel(hop, "! saved_size = %d", current_proc->saved_size);
    hop_add_insel(hop, "! params @ fp+%d", current_proc->fp_to_ab);
    hop_add_insel(hop, "! lr @ fp+4");  
    hop_add_insel(hop, "! fp @ fp+0");  
    hop_add_insel(hop, "! locals @ fp-%d to fp+0",
        current_proc->locals_size);
    hop_add_insel(hop, "! spills @ fp-%d to fp-%d",
        -current_proc->fp_to_sb, current_proc->locals_size);
    for (i=saved_regs.count-1; i>=0; i--)
    {
        struct hreg* hreg = saved_regs.item[i];
        hop_add_insel(hop, "! %s @ fp-%d",
            hreg->id, -(current_proc->fp_to_rb + hreg->offset));
    }

    if (fits_signed16(spoffset + 8) && fits_signed16(spoffset))
    {
        hop_add_insel(hop, "addiu sp, sp, %d", -(spoffset + 8));
        hop_add_insel(hop, "sw fp, %d(sp)", spoffset + 0);
        hop_add_insel(hop, "sw ra, %d(sp)", spoffset + 4);
        hop_add_insel(hop, "addiu fp, sp, %d", spoffset);
    }
    else
    {
        int alloc = (spoffset + 8 + 15) & ~15;

        hop_add_insel(hop, "li at, %d", -alloc);
        hop_add_insel(hop, "addu sp, sp, at");
        hop_add_insel(hop, "li r2, %d", alloc - 8);
        hop_add_insel(hop, "addu r2, sp, r2");
        hop_add_insel(hop, "sw fp, 0(r2)");
        hop_add_insel(hop, "sw ra, 4(r2)");
        hop_add_insel(hop, "mov fp, r2");
    }

    /* Saved reg offsets are negative. */
    for (i=0; i<saved_regs.count; i++)
    {
        struct hreg* hreg = saved_regs.item[i];
        if (hreg->attrs & burm_int_ATTR)
            add_fp_access(hop, "sw", hreg, 0,
                current_proc->fp_to_rb + hreg->offset);
        else if (hreg->attrs & burm_long_ATTR)
        {
            add_fp_access(hop, "sw", hreg, 0,
                current_proc->fp_to_rb + hreg->offset + 0);
            add_fp_access(hop, "sw", hreg, 1,
                current_proc->fp_to_rb + hreg->offset + 4);
        }
        else if (hreg->attrs & burm_float_ATTR)
            add_fp_access(hop, "swc1", hreg, 0,
                current_proc->fp_to_rb + hreg->offset);
        else if (hreg->attrs & burm_double_ATTR)
            add_fp_access(hop, "sdc1", hreg, 0,
                current_proc->fp_to_rb + hreg->offset);
        else
            fatal("unsavable non-volatile register %s", hreg->id);
    }
	return hop;
}

struct hop* platform_epilogue(void)
{
	struct hop* hop = new_hop(current_proc->exit, NULL);
    int i;

    for (i=0; i<saved_regs.count; i++)
    {
        struct hreg* hreg = saved_regs.item[i];
        if (hreg->attrs & burm_int_ATTR)
            add_fp_access(hop, "lw", hreg, 0,
                current_proc->fp_to_rb + hreg->offset);
        else if (hreg->attrs & burm_long_ATTR)
        {
            add_fp_access(hop, "lw", hreg, 0,
                current_proc->fp_to_rb + hreg->offset + 0);
            add_fp_access(hop, "lw", hreg, 1,
                current_proc->fp_to_rb + hreg->offset + 4);
        }
        else if (hreg->attrs & burm_float_ATTR)
            add_fp_access(hop, "lwc1", hreg, 0,
                current_proc->fp_to_rb + hreg->offset);
        else if (hreg->attrs & burm_double_ATTR)
            add_fp_access(hop, "ldc1", hreg, 0,
                current_proc->fp_to_rb + hreg->offset);
        else
            fatal("unloadable non-volatile register %s", hreg->id);
    }

    hop_add_insel(hop, "lw ra, 4(fp)");
    hop_add_insel(hop, "lw at, 0(fp)"); /* load old fp */
    hop_add_insel(hop, "addiu sp, fp, %d", current_proc->fp_to_ab);
    hop_add_insel(hop, "jr ra");
    hop_add_insel(hop, "mov fp, at"); /* delay slot */

	return hop;
}

struct hop* platform_move(struct basicblock* bb, struct vreg* vreg, struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

    if ((src->attrs & TYPE_ATTRS) != (dest->attrs & TYPE_ATTRS))
            fatal("hreg move of %%%d from %s to %s with mismatched types", vreg->id, src->id, dest->id);
    else
    {
        uint32_t type = src->attrs & TYPE_ATTRS;
		tracef('R', "R: non-converting move from %s to %s of type 0x%x\n", src->id, dest->id, type);

        if (!src->is_stacked && dest->is_stacked)
        {
            switch (type)
            {
                case burm_int_ATTR:
                    add_fp_access(hop, "sw", src, 0,
                        current_proc->fp_to_sb + dest->offset);
                    break;

                case burm_long_ATTR:
                    add_fp_access(hop, "sw", src, 0,
                        current_proc->fp_to_sb + dest->offset + 0);
                    add_fp_access(hop, "sw", src, 1,
                        current_proc->fp_to_sb + dest->offset + 4);
                    break;

                case burm_float_ATTR:
                    add_fp_access(hop, "swc1", src, 0,
                        current_proc->fp_to_sb + dest->offset);
                    break;

                case burm_double_ATTR:
                    add_fp_access(hop, "sdc1", src, 0,
                        current_proc->fp_to_sb + dest->offset);
                    break;

                default:
                    goto nomove;
            }
        }
        else if (src->is_stacked && !dest->is_stacked)
        {
            switch (type)
            {
                case burm_int_ATTR:
                    add_fp_access(hop, "lw", dest, 0,
                        current_proc->fp_to_sb + src->offset);
                    break;

                case burm_long_ATTR:
                    /* Can't load straight into dest because it might overlap with src. */
                    add_fp_access(hop, "lw", dest, 0,
                        current_proc->fp_to_sb + src->offset + 0);
                    hop_add_insel(hop, "mov at, %0H", dest);
                    add_fp_access(hop, "lw", dest, 1,
                        current_proc->fp_to_sb + src->offset + 4);
                    hop_add_insel(hop, "mov %0H, at", dest);
                    break;

                case burm_float_ATTR:
                    add_fp_access(hop, "lwc1", dest, 0,
                        current_proc->fp_to_sb + src->offset);
                    break;

                case burm_double_ATTR:
                    add_fp_access(hop, "ldc1", dest, 0,
                        current_proc->fp_to_sb + src->offset);
                    break;

                default:
                    goto nomove;
            }
        }
        else if (!src->is_stacked && !dest->is_stacked)
        {
            switch (type)
            {
                case burm_int_ATTR:
                    hop_add_insel(hop, "mov %H, %H", dest, src);
                    break;

                case burm_long_ATTR:
                    hop_add_insel(hop, "mov %0H, %0H", dest, src);
                    hop_add_insel(hop, "mov %1H, %1H", dest, src);
                    break;

                case burm_float_ATTR:
                    hop_add_insel(hop, "mov.s %H, %H", dest, src);
                    break;

                case burm_double_ATTR:
                    hop_add_insel(hop, "mov.d %H, %H", dest, src);
                    break;

                default:
                    goto nomove;
            }
        }
        else if (src->is_stacked && dest->is_stacked)
            fatal("tried to move stacked object %%%d of type 0x%x from %s to %s", vreg->id, type, src->id, dest->id);
        else
            goto nomove;
    }

    return hop;

nomove:
    fatal("cannot move %s to %s", src->id, dest->id);
}

static void swap_reg_and_stack(struct hop* hop, struct hreg* reg, struct hreg* stack)
{
    switch (reg->attrs & TYPE_ATTRS)
    {
        case burm_int_ATTR:
            hop_add_insel(hop, "mov at, %H", reg);
            add_fp_access(hop, "lw", reg, 0,
                current_proc->fp_to_sb + stack->offset);
            add_fp_reg_access(hop, "sw at",
                current_proc->fp_to_sb + stack->offset);
            break;

        case burm_long_ATTR:
            hop_add_insel(hop, "mov at, %0H", reg);
            add_fp_access(hop, "lw", reg, 0,
                current_proc->fp_to_sb + stack->offset + 0);
            add_fp_reg_access(hop, "sw at",
                current_proc->fp_to_sb + stack->offset + 0);

            hop_add_insel(hop, "mov at, %1H", reg);
            add_fp_access(hop, "lw", reg, 1,
                current_proc->fp_to_sb + stack->offset + 4);
            add_fp_reg_access(hop, "sw at",
                current_proc->fp_to_sb + stack->offset + 4);
            break;

        case burm_float_ATTR:
            hop_add_insel(hop, "mov.s f30, %H", reg);
            add_fp_access(hop, "lwc1", reg, 0,
                current_proc->fp_to_sb + stack->offset);
            add_fp_reg_access(hop, "swc1 f30",
                current_proc->fp_to_sb + stack->offset);
            break;

        case burm_double_ATTR:
            hop_add_insel(hop, "mov.d f30, %H", reg);
            add_fp_access(hop, "ldc1", reg, 0,
                current_proc->fp_to_sb + stack->offset);
            add_fp_reg_access(hop, "sdc1 f30",
                current_proc->fp_to_sb + stack->offset);
            break;

        default:
            fatal("cannot swap %s and %s", reg->id, stack->id);
    }
}

static void swap_stack_and_stack(struct hop* hop, struct hreg* src, struct hreg* dest)
{
    switch (src->attrs & TYPE_ATTRS)
    {
        case burm_int_ATTR:
        case burm_float_ATTR:
            hop_add_insel(hop, "addiu sp, sp, -4");
            if (src->attrs & burm_int_ATTR)
            {
                add_fp_access(hop, "lw", src, 0,
                    current_proc->fp_to_sb + src->offset);
                hop_add_insel(hop, "sw at, 0(sp)");
                add_fp_access(hop, "lw", dest, 0,
                    current_proc->fp_to_sb + dest->offset);
                add_fp_reg_access(hop, "sw at",
                    current_proc->fp_to_sb + src->offset);
                hop_add_insel(hop, "lw at, 0(sp)");
                add_fp_reg_access(hop, "sw at",
                    current_proc->fp_to_sb + dest->offset);
            }
            else
            {
                add_fp_access(hop, "lwc1", src, 0,
                    current_proc->fp_to_sb + src->offset);
                hop_add_insel(hop, "swc1 f30, 0(sp)");
                add_fp_access(hop, "lwc1", dest, 0,
                    current_proc->fp_to_sb + dest->offset);
                add_fp_reg_access(hop, "swc1 f30",
                    current_proc->fp_to_sb + src->offset);
                hop_add_insel(hop, "lwc1 f30, 0(sp)");
                add_fp_reg_access(hop, "swc1 f30",
                    current_proc->fp_to_sb + dest->offset);
            }
            hop_add_insel(hop, "addiu sp, sp, 4");
            break;

        case burm_long_ATTR:
        case burm_double_ATTR:
            hop_add_insel(hop, "addiu sp, sp, -8");
            if (src->attrs & burm_long_ATTR)
            {
                add_fp_access(hop, "lw", src, 0,
                    current_proc->fp_to_sb + src->offset + 0);
                hop_add_insel(hop, "sw at, 0(sp)");
                add_fp_access(hop, "lw", src, 1,
                    current_proc->fp_to_sb + src->offset + 4);
                hop_add_insel(hop, "sw at, 4(sp)");

                add_fp_access(hop, "lw", dest, 0,
                    current_proc->fp_to_sb + dest->offset + 0);
                add_fp_reg_access(hop, "sw at",
                    current_proc->fp_to_sb + src->offset + 0);
                add_fp_access(hop, "lw", dest, 1,
                    current_proc->fp_to_sb + dest->offset + 4);
                add_fp_reg_access(hop, "sw at",
                    current_proc->fp_to_sb + src->offset + 4);

                hop_add_insel(hop, "lw at, 0(sp)");
                add_fp_reg_access(hop, "sw at",
                    current_proc->fp_to_sb + dest->offset + 0);
                hop_add_insel(hop, "lw at, 4(sp)");
                add_fp_reg_access(hop, "sw at",
                    current_proc->fp_to_sb + dest->offset + 4);
            }
            else
            {
                add_fp_access(hop, "ldc1", src, 0,
                    current_proc->fp_to_sb + src->offset);
                hop_add_insel(hop, "sdc1 f30, 0(sp)");
                add_fp_access(hop, "ldc1", dest, 0,
                    current_proc->fp_to_sb + dest->offset);
                add_fp_reg_access(hop, "sdc1 f30",
                    current_proc->fp_to_sb + src->offset);
                hop_add_insel(hop, "ldc1 f30, 0(sp)");
                add_fp_reg_access(hop, "sdc1 f30",
                    current_proc->fp_to_sb + dest->offset);
            }
            hop_add_insel(hop, "addiu sp, sp, 8");
            break;

        default:
            fatal("cannot swap %s and %s", src->id, dest->id);
    }
}

struct hop* platform_swap(struct basicblock* bb, struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);

	tracef('R', "R: swap of %s to %s\n", src->id, dest->id);
    assert((src->attrs & TYPE_ATTRS) == (dest->attrs & TYPE_ATTRS));

    if (src->is_stacked && dest->is_stacked)
    {
        swap_stack_and_stack(hop, src, dest);
    }
    else if (src->is_stacked || dest->is_stacked)
    {
        struct hreg* reg = src->is_stacked ? dest : src;
        struct hreg* stack = src->is_stacked ? src : dest;
        swap_reg_and_stack(hop, reg, stack);
    }
    else
    {
        switch (src->attrs & TYPE_ATTRS)
        {
            case burm_int_ATTR:
                hop_add_insel(hop, "mov at, %H", src);
                hop_add_insel(hop, "mov %H, %H", src, dest);
                hop_add_insel(hop, "mov %H, at", dest);
                break;

            case burm_long_ATTR:
                hop_add_insel(hop, "mov at, %0H", src);
                hop_add_insel(hop, "mov %0H, %0H", src, dest);
                hop_add_insel(hop, "mov %0H, at", dest);

                hop_add_insel(hop, "mov at, %1H", src);
                hop_add_insel(hop, "mov %1H, %1H", src, dest);
                hop_add_insel(hop, "mov %1H, at", dest);
                break;

            case burm_float_ATTR:
                hop_add_insel(hop, "mov.s f30, %H", src);
                hop_add_insel(hop, "mov.s %H, %H", src, dest);
                hop_add_insel(hop, "mov.s %H, f30", dest);
                break;

            case burm_double_ATTR:
                hop_add_insel(hop, "mov.d f30, %H", src);
                hop_add_insel(hop, "mov.d %H, %H", src, dest);
                hop_add_insel(hop, "mov.d %H, f30", dest);
                break;

            default:
                fatal("cannot swap %s and %s", src->id, dest->id);
        }
    }

    return hop;
}

const char* platform_label(const char* label)
{
    /* Labels starting with . are internal, not exported, and don't need mangling. */

    if (label[0] == '.')
        return label;

    /* Otherwise, mangle. */

    return aprintf("_%s", label);
}

/* vim: set sw=4 ts=4 expandtab : */

