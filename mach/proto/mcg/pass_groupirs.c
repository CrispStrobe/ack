#include "mcg.h"

static ARRAYOF(struct ir) rootirs;

/* Sentinel pointer distinct from NULL and any real struct ir* */
static struct ir clear_sentinel;

static void mark_for_clear(struct ir* ir)
{
    if (ir->root == &clear_sentinel)
        return;
    ir->root = &clear_sentinel;

    if (ir->left)
        mark_for_clear(ir->left);
    if (ir->right)
        mark_for_clear(ir->right);
}

static void clear_marked(struct ir* ir)
{
    if (ir->root != &clear_sentinel)
        return;
    ir->root = NULL;

    if (ir->left)
        clear_marked(ir->left);
    if (ir->right)
        clear_marked(ir->right);
}

static void collect_and_clear_roots(void)
{
    int i;

    rootirs.count = 0;
    for (i=0; i<current_proc->blocks.count; i++)
    {
        struct basicblock* bb = current_proc->blocks.item[i];
        int j;

        for (j=0; j<bb->irs.count; j++)
        {
            struct ir* ir = bb->irs.item[j];
            mark_for_clear(ir);
            array_append(&rootirs, ir);
        }
    }

    for (i=0; i<rootirs.count; i++)
        clear_marked(rootirs.item[i]);
}

static void find_roots(void)
{
	int i;

	for (i=0; i<rootirs.count; i++)
	{
		struct ir* ir = rootirs.item[i];
		assert(!ir->root);
		ir->root = ir;
	}
}

static void recursively_mark_root(struct ir* node, struct ir* root)
{
	if (node != root)
	{
		if (node->root)
			return;
		node->root = root;
	}

	if (node->left)
		recursively_mark_root(node->left, root);
	if (node->right)
		recursively_mark_root(node->right, root);
}

static void find_non_roots(void)
{
	int i;

	for (i=0; i<rootirs.count; i++)
	{
		struct ir* ir = rootirs.item[i];
		recursively_mark_root(ir, ir);
	}
}

void pass_group_irs(void)
{
	collect_and_clear_roots();
	find_roots();
	find_non_roots();
}

/* vim: set sw=4 ts=4 expandtab : */


