#include "mcg.h"

void pass_add_prologue_epilogue(void)
{
    int i, j, k;

    current_proc->usedregs.count = 0;
    for (i=0; i<cfg.preorder.count; i++)
    {
        struct basicblock* bb = cfg.preorder.item[i];

        for (j=0; j<bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];

            for (k=0; k<hop->regsin.count; k++)
            {
                struct hreg* hreg = hop->regsin.item[k].left;
                if (!hreg->is_stacked)
                    array_appendu(&current_proc->usedregs, hreg);
            }

            for (k=0; k<hop->regsout.count; k++)
            {
                struct hreg* hreg = hop->regsout.item[k].left;
                if (!hreg->is_stacked)
                    array_appendu(&current_proc->usedregs, hreg);
            }
        }
    }

    if (current_proc->save_all_registers)
    {
        const struct burm_register_data* brd = burm_register_data;

        /* Stack-copy coroutines restore one dangerous routine's frame through
         * another one's epilogue. Every such frame needs the same register
         * layout, including registers only used by its caller. Rebuild the
         * list in declaration order instead of retaining use-dependent order.
         * Platforms select the nonvolatile entries they must preserve. */
        current_proc->usedregs.count = 0;
        while (brd->id)
            array_append(&current_proc->usedregs, new_hreg(brd++));
    }

	platform_calculate_offsets();

	array_insert(&current_proc->entry->hops, platform_prologue(), 0);

	if (current_proc->exit)
	{
		current_proc->exit->hops.count = 0;
		array_append(&current_proc->exit->hops, platform_epilogue());
	}
}

/* vim: set sw=4 ts=4 expandtab : */

