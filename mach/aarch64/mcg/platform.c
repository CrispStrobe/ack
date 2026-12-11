#include "mcg.h"
#include "astring.h"

/* At entry, x28 points to the caller's packed arguments and sp is its
 * aligned floor. Save the argument base separately from the frame pointer:
 * the gap between input x28 and input sp depends on the call site. */

void platform_calculate_offsets(void)
{
    if (current_proc->save_all_registers)
        fatal("AArch64 checkpoint does not support nonlocal frames");
    int locals = current_proc->locals_size;
    int spills = current_proc->spills_size;
    if (locals < 0 || locals > 4080 || spills < 0 || spills > 4080 - locals)
        fatal("AArch64 checkpoint frame out of range");
    current_proc->fp_to_sb = -(locals + spills);
    current_proc->fp_to_ab = 0; /* Based at the saved incoming x28. */
    current_proc->fp_to_lb = 0; /* Based at x29. */
}

struct hop* platform_prologue(void)
{
    int frame = (-current_proc->fp_to_sb + 15) & ~15;
    struct hop* hop = new_hop(current_proc->entry, NULL);
    hop_add_insel(hop, "stp x29, x30, [sp, #-32]!");
    hop_add_insel(hop, "mov x29, sp");
    hop_add_insel(hop, "str x28, [x29, #16]");
    if (frame)
        hop_add_insel(hop, "sub sp, sp, #%d", frame);
    hop_add_insel(hop, "mov x28, sp");
    return hop;
}

struct hop* platform_epilogue(void)
{
    struct hop* hop = new_hop(current_proc->exit, NULL);
    hop_add_insel(hop, "mov sp, x29");
    hop_add_insel(hop, "ldr x28, [x29, #16]");
    hop_add_insel(hop, "ldp x29, x30, [sp], #32");
    hop_add_insel(hop, "ret");
    return hop;
}

struct hop* platform_move(struct basicblock* bb, struct vreg* vreg,
        struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);
    if (!(src->attrs & dest->attrs & (burm_int_ATTR | burm_long_ATTR)))
        fatal("AArch64 checkpoint does not support this register move");
    /* %S resolves at emission, after the allocator has laid out spills. */
    if (src->is_stacked && dest->is_stacked)
    {
        const char* temp = (src->attrs & burm_long_ATTR) ? "x17" : "w17";
        hop_add_insel(hop, "add x16, x29, #%S", src);
        hop_add_insel(hop, "ldr %s, [x16]", temp);
        hop_add_insel(hop, "add x16, x29, #%S", dest);
        hop_add_insel(hop, "str %s, [x16]", temp);
    }
    else if (src->is_stacked || dest->is_stacked)
    {
        struct hreg* slot = src->is_stacked ? src : dest;
        hop_add_insel(hop, "add x16, x29, #%S", slot);
        if (src->is_stacked)
            hop_add_insel(hop, "ldr %H, [x16]", dest);
        else
            hop_add_insel(hop, "str %H, [x16]", src);
    }
    else
        hop_add_insel(hop, "mov %H, %H", dest, src);
    return hop;
}

struct hop* platform_swap(struct basicblock* bb, struct hreg* src, struct hreg* dest)
{
    struct hop* hop = new_hop(bb, NULL);
    const char* scratch = (src->attrs & burm_long_ATTR) ? "x16" : "w16";
    if (src->is_stacked || dest->is_stacked ||
            ((src->attrs ^ dest->attrs) & burm_long_ATTR))
        fatal("AArch64 checkpoint does not support this register swap");
    hop_add_insel(hop, "mov %s, %H", scratch, src);
    hop_add_insel(hop, "mov %H, %H", src, dest);
    hop_add_insel(hop, "mov %H, %s", dest, scratch);
    return hop;
}

const char* platform_label(const char* label)
{
    return (label[0] == '.') ? label : aprintf("_%s", label);
}

const char* platform_procedure_prefix(void)
{
    return NULL;
}
