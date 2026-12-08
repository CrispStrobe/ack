#include "mcg.h"

struct graph_data cfg;
struct dominance_data dominance;

static bool collect_outputs_cb(struct ir* ir, void* user)
{
    struct basicblock* caller = user;

    if (ir->opcode == IR_BLOCK)
    {
        if (!array_appendu(&caller->nexts, ir->u.bvalue))
        {
            array_appendu(&ir->u.bvalue->prevs, caller);
            if (cfg_dot_file)
                pmap_add(&cfg.graph, caller, ir->u.bvalue);
        }
    }
    return false;
}

static void update_block_pointers_from_ir(void)
{
    int i, j;

    for (i=0; i<current_proc->blocks.count; i++)
    {
        struct basicblock* bb = current_proc->blocks.item[i];
        bb->prevs.count = bb->nexts.count = 0;
    }

    for (i=0; i<current_proc->blocks.count; i++)
    {
        struct basicblock* bb = current_proc->blocks.item[i];
        for (j=0; j<bb->irs.count; j++)
            ir_walk(bb->irs.item[j], collect_outputs_cb, bb);
    }

    for (i=0; i<current_proc->blocks.count; i++)
    {
        struct basicblock* bb = current_proc->blocks.item[i];

        for (j=0; j<bb->nexts.count; j++)
        {
            tracef('D', "D: cfg graph %s -> %s\n",
                bb->name,
                bb->nexts.item[j]->name);
        }
    }
}

static int next_visit_mark(void)
{
    static int mark = 0;
    return ++mark;
}

static void recursively_walk_cfg_graph(struct basicblock* bb, int mark)
{
    int i;

    if (bb->visit_mark == mark)
        return;
    bb->visit_mark = mark;

    array_append(&cfg.preorder, bb);

    for (i=0; i<bb->nexts.count; i++)
        recursively_walk_cfg_graph(bb->nexts.item[i], mark);

    bb->order = cfg.postorder.count;
    array_append(&cfg.postorder, bb);
}

static void walk_cfg_graph(void)
{
    int i;
    int mark = next_visit_mark();

    cfg.preorder.count = 0;
    cfg.postorder.count = 0;
    recursively_walk_cfg_graph(cfg.entry, mark);

    for (i=0; i<cfg.preorder.count; i++)
    {
        tracef('G', "G: cfg preorder: %s\n",
            cfg.preorder.item[i]->name);
    }
}

static struct basicblock* intersect(struct basicblock* p1, struct basicblock* p2)
{
    while (p1 != p2)
    {
        while (p1->order < p2->order)
            p1 = p1->idom;

        while (p2->order < p1->order)
            p2 = p2->idom;
    }

    return p1;
}

static void calculate_dominance_graph(void)
{
    /* This is the algorithm described here:
     *
     * Cooper, Keith D., Timothy J. Harvey, and Ken Kennedy.
     * "A simple, fast dominance algorithm."
     * Software Practice & Experience 4.1-10 (2001): 1-8.
     *
     * https://www.cs.rice.edu/~keith/EMBED/dom.pdf
     */

    int i, j;
    bool changed;

    dominance.graph.count = 0;
    for (i=0; i<cfg.postorder.count; i++)
    {
        struct basicblock* bb = cfg.postorder.item[i];
        bb->idom = NULL;
        bb->dom_children.count = 0;
    }

    /* The entry block dominates itself. */

    cfg.entry->idom = cfg.entry;

    do
    {
        changed = false;

        for (i = cfg.postorder.count-2; i >= 0; i--)
        {
            struct basicblock* b = cfg.postorder.item[i];
            struct basicblock* new_idom = NULL;
            for (j=0; j<b->prevs.count; j++)
            {
                struct basicblock* p = b->prevs.item[j];

                /* Skip unprocessed blocks. */
                if (!p->idom)
                    continue;

                if (!new_idom)
                    new_idom = p;
                else
                    new_idom = intersect(p, new_idom);
            }

            if (b->idom != new_idom)
            {
                b->idom = new_idom;
                changed = true;
            }
        }
    }
    while (changed);

    /* Materialize dom_children (and dominance.graph if -D is active) in O(V). */
    for (i=0; i<cfg.preorder.count; i++)
    {
        struct basicblock* b = cfg.preorder.item[i];
        if (b->idom)
        {
            if (dominance_dot_file)
                pmap_add(&dominance.graph, b, b->idom);
            if (b->idom != b)
                array_append(&b->idom->dom_children, b);
        }
    }

    for (i=0; i<dominance.graph.count; i++)
    {
        tracef('G', "G: dominance graph: %s -> %s\n",
            dominance.graph.item[i].right->name,
            dominance.graph.item[i].left->name);
    }
}

static void recursively_walk_dominance_graph(struct basicblock* bb, int mark)
{
    int i;

    if (bb->visit_mark == mark)
        return;
    bb->visit_mark = mark;

    array_append(&dominance.preorder, bb);

    for (i=0; i<bb->dom_children.count; i++)
        recursively_walk_dominance_graph(bb->dom_children.item[i], mark);

    array_append(&dominance.postorder, bb);
}

static void walk_dominance_graph(void)
{
    int i;
    int mark = next_visit_mark();

    dominance.preorder.count = 0;
    dominance.postorder.count = 0;
    recursively_walk_dominance_graph(cfg.entry, mark);

    for (i=0; i<dominance.preorder.count; i++)
    {
        tracef('G', "G: dominance preorder: %s\n",
            dominance.preorder.item[i]->name);
    }
}

void update_graph_data(void)
{
    cfg.entry = current_proc->blocks.item[0];
    cfg.graph.count = 0;
    update_block_pointers_from_ir();

    walk_cfg_graph();
    assert(cfg.postorder.count == current_proc->blocks.count);
    assert(cfg.preorder.count == current_proc->blocks.count);

    calculate_dominance_graph();
    
    walk_dominance_graph();
    assert(dominance.postorder.count == cfg.preorder.count);
    assert(dominance.preorder.count == cfg.preorder.count);
}

/* vim: set sw=4 ts=4 expandtab : */

