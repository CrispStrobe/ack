#include "mcg.h"

static void note_alias(struct basicblock* target, struct basicblock* merged)
{
    int i;
    static ARRAYOF(struct blockalias) claimed;

    /* Only a name that some .data word refers to needs to keep its label: an
     * EM switch descriptor block holds the addresses of its case targets, and
     * mcg emits those as `.data4 label+0` even though the switch itself is
     * lowered to a chain of compares.  Every other reference is IR and is
     * rewritten here (which is why the merged block then falls to the
     * dead-block pass). */

    if (target == merged)
        return;
    if (!data_label_referenced(merged->name))
        return;

    /* The rewrite is one level per reference, so two references can end up
     * claiming the same abandoned name for different targets.  A single
     * label is enough for the assembler, and both targets hold equivalent
     * code (the name is unreachable, or the block's own label is emitted). */

    for (i = 0; i < claimed.count; i++)
        if (strcmp(claimed.item[i]->name, merged->name) == 0)
            return;

    {
        struct blockalias* alias = calloc(1, sizeof(*alias));
        alias->name = merged->name;
        alias->block = merged;
        array_append(&claimed, alias);
        array_append(&target->aliases, alias);
    }
}

static bool rewrite_jumps_cb(struct ir* ir, void* user)
{
    if (ir->opcode == IR_BLOCK)
    {
        struct basicblock* bb = ir->u.bvalue;
		if (!bb->is_fake
			&& (bb->irs.count > 0)
            && (bb->irs.item[0]->opcode == IR_JUMP)
            && (bb->irs.item[0]->left->opcode == IR_BLOCK))
        {
            struct basicblock* target = bb->irs.item[0]->left->u.bvalue;
            note_alias(target, bb);
            ir->u.bvalue = target;
        }
    }

    return false;
}

static void rewrite_jumps(struct basicblock* bb)
{
    int i;

    for (i=0; i<bb->irs.count; i++)
    {
        struct ir* ir = bb->irs.item[i];
        ir_walk(ir, rewrite_jumps_cb, NULL);
    }
}

void pass_eliminate_trivial_blocks(void)
{
    int i;

    for (i=0; i<current_proc->blocks.count; i++)
    {
        struct basicblock* bb = current_proc->blocks.item[i];
        rewrite_jumps(bb);
    }
}

/* vim: set sw=4 ts=4 expandtab : */
