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
 * need an address in a scratch register instead.  r8 is volatile and never
 * holds a return value or argument, so it is safe to use in prologue/epilogue. */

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

    hop_add_insel(hop, "li r8, %d", offset);
    hop_add_insel(hop, "addu r8, fp, r8");
    hop_add_insel(hop, aprintf("%s %%%dH, 0(r8)", op, index), reg);
}

static void add_fp_double_store(struct hop* hop, struct hreg* reg, int offset)
{
    if (fits_signed16(offset) && fits_signed16(offset + 4))
    {
        hop_add_insel(hop, "mfc1 at, %H", reg);
        hop_add_insel(hop, "sw at, %d(fp)", offset);
        hop_add_insel(hop, "mfhc1 at, %H", reg);
        hop_add_insel(hop, "sw at, %d(fp)", offset + 4);
        return;
    }

    hop_add_insel(hop, "li r8, %d", offset);
    hop_add_insel(hop, "addu r8, fp, r8");
    hop_add_insel(hop, "mfc1 at, %H", reg);
    hop_add_insel(hop, "sw at, 0(r8)");
    hop_add_insel(hop, "mfhc1 at, %H", reg);
    hop_add_insel(hop, "sw at, 4(r8)");
}

static void add_fp_double_load(struct hop* hop, struct hreg* reg, int offset)
{
    if (fits_signed16(offset) && fits_signed16(offset + 4))
    {
        hop_add_insel(hop, "lw at, %d(fp)", offset);
        hop_add_insel(hop, "mtc1 at, %H", reg);
        hop_add_insel(hop, "lw at, %d(fp)", offset + 4);
        hop_add_insel(hop, "mthc1 at, %H", reg);
        return;
    }

    hop_add_insel(hop, "li r8, %d", offset);
    hop_add_insel(hop, "addu r8, fp, r8");
    hop_add_insel(hop, "lw at, 0(r8)");
    hop_add_insel(hop, "mtc1 at, %H", reg);
    hop_add_insel(hop, "lw at, 4(r8)");
    hop_add_insel(hop, "mthc1 at, %H", reg);
}

/* Is the only word of this register saved already, in a pair? */
static bool is_saved(const struct hreg* hreg)
{
    int i, j;

    for (i=0; i<saved_regs.count; i++)
    {
        const struct hreg* pair = saved_regs.item[i];

        for (j=0; j<((pair->attrs & burm_long_ATTR) ? 2 : 1); j++)
            if (strcmp(pair->brd->names[j], hreg->brd->names[0]) == 0)
                return true;
    }
    return false;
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
            ((hreg->attrs & burm_int_ATTR) || (hreg->attrs & burm_float_ATTR)) &&
            !is_saved(hreg))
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
        hop_add_insel(hop, "li r8, %d", alloc - 8);
        hop_add_insel(hop, "addu r8, sp, r8");
        hop_add_insel(hop, "sw fp, 0(r8)");
        hop_add_insel(hop, "sw ra, 4(r8)");
        hop_add_insel(hop, "mov fp, r8");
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
            add_fp_double_store(hop, hreg,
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
            add_fp_double_load(hop, hreg,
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
            /* platform_move runs before platform_calculate_offsets(), so
             * spill slot offsets must use deferred %S. Materializing fp+%S
             * via li/addu handles both small and >32 KB stack frames. */
            switch (type)
            {
                case burm_int_ATTR:
                    hop_add_insel(hop, "li at, %S ! %H", dest, dest);
                    hop_add_insel(hop, "addu at, fp, at");
                    hop_add_insel(hop, "sw %H, 0(at)", src);
                    break;

                case burm_long_ATTR:
                    hop_add_insel(hop, "li at, %S ! %H", dest, dest);
                    hop_add_insel(hop, "addu at, fp, at");
                    hop_add_insel(hop, "sw %0H, 0(at)", src);
                    hop_add_insel(hop, "sw %1H, 4(at)", src);
                    break;

                case burm_float_ATTR:
                    hop_add_insel(hop, "li at, %S ! %H", dest, dest);
                    hop_add_insel(hop, "addu at, fp, at");
                    hop_add_insel(hop, "swc1 %H, 0(at)", src);
                    break;

                case burm_double_ATTR:
                    hop_add_insel(hop, "addiu sp, sp, -4");
                    hop_add_insel(hop, "sw r8, 0(sp)");
                    hop_add_insel(hop, "li r8, %S ! %H", dest, dest);
                    hop_add_insel(hop, "addu r8, fp, r8");
                    hop_add_insel(hop, "mfc1 at, %H", src);
                    hop_add_insel(hop, "sw at, 0(r8)");
                    hop_add_insel(hop, "mfhc1 at, %H", src);
                    hop_add_insel(hop, "sw at, 4(r8)");
                    hop_add_insel(hop, "lw r8, 0(sp)");
                    hop_add_insel(hop, "addiu sp, sp, 4");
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
                    hop_add_insel(hop, "li at, %S ! %H", src, src);
                    hop_add_insel(hop, "addu at, fp, at");
                    hop_add_insel(hop, "lw %H, 0(at)", dest);
                    break;

                case burm_long_ATTR:
                    hop_add_insel(hop, "li at, %S ! %H", src, src);
                    hop_add_insel(hop, "addu at, fp, at");
                    hop_add_insel(hop, "lw %0H, 0(at)", dest);
                    hop_add_insel(hop, "lw %1H, 4(at)", dest);
                    break;

                case burm_float_ATTR:
                    hop_add_insel(hop, "li at, %S ! %H", src, src);
                    hop_add_insel(hop, "addu at, fp, at");
                    hop_add_insel(hop, "lwc1 %H, 0(at)", dest);
                    break;

                case burm_double_ATTR:
                    hop_add_insel(hop, "addiu sp, sp, -4");
                    hop_add_insel(hop, "sw r8, 0(sp)");
                    hop_add_insel(hop, "li r8, %S ! %H", src, src);
                    hop_add_insel(hop, "addu r8, fp, r8");
                    hop_add_insel(hop, "lw at, 0(r8)");
                    hop_add_insel(hop, "mtc1 at, %H", dest);
                    hop_add_insel(hop, "lw at, 4(r8)");
                    hop_add_insel(hop, "mthc1 at, %H", dest);
                    hop_add_insel(hop, "lw r8, 0(sp)");
                    hop_add_insel(hop, "addiu sp, sp, 4");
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
        {
            int words;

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
                    goto nomove;
            }

            hop_add_insel(hop, "addiu sp, sp, -8");
            hop_add_insel(hop, "sw r8, 0(sp)");
            hop_add_insel(hop, "sw r9, 4(sp)");
            hop_add_insel(hop, "li r8, %S ! %H", src, src);
            hop_add_insel(hop, "addu r8, fp, r8");
            hop_add_insel(hop, "li r9, %S ! %H", dest, dest);
            hop_add_insel(hop, "addu r9, fp, r9");
            hop_add_insel(hop, "lw at, 0(r8)");
            hop_add_insel(hop, "sw at, 0(r9)");
            if (words == 2)
            {
                hop_add_insel(hop, "lw at, 4(r8)");
                hop_add_insel(hop, "sw at, 4(r9)");
            }
            hop_add_insel(hop, "lw r8, 0(sp)");
            hop_add_insel(hop, "lw r9, 4(sp)");
            hop_add_insel(hop, "addiu sp, sp, 8");
        }
        else
            goto nomove;
    }

    return hop;

nomove:
    fatal("cannot move %s to %s", src->id, dest->id);
}

static void swap_reg_and_stack(struct hop* hop, struct hreg* reg, struct hreg* stack)
{
    /* Pick a temporary base register guaranteed disjoint from reg (including
     * r8r9), save it on the stack, and use deferred %S so large frames work. */
    const char* base = (strncmp(reg->id, "r8", 2) == 0) ? "r4" : "r8";

    hop_add_insel(hop, "addiu sp, sp, -4");
    hop_add_insel(hop, "sw %s, 0(sp)", base);
    hop_add_insel(hop, aprintf("li %s, %%S ! %%H", base), stack, stack);
    hop_add_insel(hop, "addu %s, fp, %s", base, base);

    switch (reg->attrs & TYPE_ATTRS)
    {
        case burm_int_ATTR:
            hop_add_insel(hop, "mov at, %H", reg);
            hop_add_insel(hop, aprintf("lw %%H, 0(%s)", base), reg);
            hop_add_insel(hop, "sw at, 0(%s)", base);
            break;

        case burm_long_ATTR:
            hop_add_insel(hop, "mov at, %0H", reg);
            hop_add_insel(hop, aprintf("lw %%0H, 0(%s)", base), reg);
            hop_add_insel(hop, "sw at, 0(%s)", base);

            hop_add_insel(hop, "mov at, %1H", reg);
            hop_add_insel(hop, aprintf("lw %%1H, 4(%s)", base), reg);
            hop_add_insel(hop, "sw at, 4(%s)", base);
            break;

        case burm_float_ATTR:
            hop_add_insel(hop, "mov.s f30, %H", reg);
            hop_add_insel(hop, aprintf("lwc1 %%H, 0(%s)", base), reg);
            hop_add_insel(hop, "swc1 f30, 0(%s)", base);
            break;

        case burm_double_ATTR:
            hop_add_insel(hop, "mov.d f30, %H", reg);
            hop_add_insel(hop, "lw at, 0(%s)", base);
            hop_add_insel(hop, "mtc1 at, %H", reg);
            hop_add_insel(hop, "lw at, 4(%s)", base);
            hop_add_insel(hop, "mthc1 at, %H", reg);
            hop_add_insel(hop, "mfc1 at, f30");
            hop_add_insel(hop, "sw at, 0(%s)", base);
            hop_add_insel(hop, "mfhc1 at, f30");
            hop_add_insel(hop, "sw at, 4(%s)", base);
            break;

        default:
            fatal("cannot swap %s and %s", reg->id, stack->id);
    }

    hop_add_insel(hop, "lw %s, 0(sp)", base);
    hop_add_insel(hop, "addiu sp, sp, 4");
}

static void swap_stack_and_stack(struct hop* hop, struct hreg* src, struct hreg* dest)
{
    int words;

    switch (src->attrs & TYPE_ATTRS)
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
            fatal("cannot swap %s and %s", src->id, dest->id);
    }

    hop_add_insel(hop, "addiu sp, sp, -12");
    hop_add_insel(hop, "sw r8, 0(sp)");
    hop_add_insel(hop, "sw r9, 4(sp)");
    hop_add_insel(hop, "sw r10, 8(sp)");

    hop_add_insel(hop, "li r8, %S ! %H", src, src);
    hop_add_insel(hop, "addu r8, fp, r8");
    hop_add_insel(hop, "li r9, %S ! %H", dest, dest);
    hop_add_insel(hop, "addu r9, fp, r9");

    hop_add_insel(hop, "lw at, 0(r8)");
    hop_add_insel(hop, "lw r10, 0(r9)");
    hop_add_insel(hop, "sw r10, 0(r8)");
    hop_add_insel(hop, "sw at, 0(r9)");

    if (words == 2)
    {
        hop_add_insel(hop, "lw at, 4(r8)");
        hop_add_insel(hop, "lw r10, 4(r9)");
        hop_add_insel(hop, "sw r10, 4(r8)");
        hop_add_insel(hop, "sw at, 4(r9)");
    }

    hop_add_insel(hop, "lw r8, 0(sp)");
    hop_add_insel(hop, "lw r9, 4(sp)");
    hop_add_insel(hop, "lw r10, 8(sp)");
    hop_add_insel(hop, "addiu sp, sp, 12");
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

const char* platform_procedure_prefix(void)
{
    /* No per-procedure label decoration on mips. */
    return NULL;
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

