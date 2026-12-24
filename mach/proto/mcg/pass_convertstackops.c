#include "mcg.h"

static PMAPOF(struct basicblock, struct ir) pops;
static PMAPOF(struct basicblock, struct ir) pushes;

/* Does this change what is on top of the stack?  A call may read its
 * arguments there, so a push before it is not the block's result. */
static bool moves_stack(struct ir* ir)
{
    return ir->opcode == IR_PUSH || ir_find(ir, IR_POP)
        || ir_find(ir, IR_STACKADJUST) || ir_find(ir, IR_SETSP)
        || ir_find(ir, IR_GETSP) || ir_find(ir, IR_CALL);
}

static struct ir* get_last_push(struct basicblock* bb)
{
    int i;

    for (i=bb->irs.count-1; i>=0; i--)
    {
        struct ir* ir = bb->irs.item[i];

        if (ir->opcode == IR_PUSH)
            return ir;
        if (moves_stack(ir))
            return NULL;
    }

    return NULL;
}

static struct ir* get_first_pop(struct basicblock* bb)
{
    int i;

    for (i=0; i<bb->irs.count; i++)
    {
        struct ir* irr;
        struct ir* ir = bb->irs.item[i];

        irr = ir_find(ir, IR_POP);
        if (irr)
            return irr;
        if (moves_stack(ir))
            return NULL;
    }

    return NULL;
}

static void convert_block(struct basicblock* bb)
{
    int i, j;
    struct ir* ir;

    /* Each round takes one value off the stack. */
    for (;;)
    {
        struct ir* lastpush = get_last_push(bb);
        if (!lastpush)
            return;
        pushes.count = pops.count = 0;

        /* Abort unless *every* successor block of this one starts with a pop
         * of the same size... */

        for (i=0; i<bb->nexts.count; i++)
        {
            struct basicblock* outbb = bb->nexts.item[i];

            ir = get_first_pop(outbb);
            if (!ir || (ir->size != lastpush->size))
                return;
            pmap_add(&pops, outbb, ir);

            /* Also abort unless *every* predecessor block of the one we've
             * just found *also* ends in a push of the same size. */

            for (j=0; j<outbb->prevs.count; j++)
            {
                struct basicblock* inbb = outbb->prevs.item[j];

                ir = get_last_push(inbb);
                if (!ir || (ir->size != lastpush->size))
                    return;
                pmap_add(&pushes, inbb, ir);
            }
        }

        /* If we didn't actually find anything, give up. */

        if ((pushes.count == 0) || (pops.count == 0))
            return;
            
        /* Okay, now we can wire them all up. */

        for (i=0; i<pushes.count; i++)
        {
            struct ir* ir = pushes.item[i].right;
            ir->opcode = IR_NOP;
        }

        for (i=0; i<pops.count; i++)
        {
            struct basicblock* outbb = pops.item[i].left;
            struct ir* ir = pops.item[i].right;

            assert(pushes.count > 0);
            if (pushes.count == 1)
            {
                /* The push happened in exactly one place; that means we don't need a phi and can
                 * just import the value directly. */

                struct ir* src = pushes.item[0].right;
                ir->opcode = IR_NOP;
                ir->left = src;
            }
            else
            {
                /* The push could have happened in one of several places; we need a phi. */

                struct ir* phi = new_ir0(IR_PHI, ir->size);
                for (j=0; j<pushes.count; j++)
                {
                    pmap_add(&phi->u.phivalue,
                        pushes.item[j].left,
                        pushes.item[j].right);
                }
                phi->root = phi;
                *ir = *phi;
            }
        }
    }
}

void pass_convert_stack_ops(void)
{
    int i;

    for (i=0; i<cfg.preorder.count; i++)
        convert_block(cfg.preorder.item[i]);
}

/* vim: set sw=4 ts=4 expandtab : */
