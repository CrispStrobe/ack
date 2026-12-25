/*
 * Target-independent MCG IR, CFG, liveness, and register-allocation verifier.
 *
 * Enabled at runtime when ACK_MCG_VERIFY is set to a non-empty value other
 * than "0". Zero overhead when unset.
 */
#include "mcg.h"

static bool verify_enabled(void)
{
    static int cached = -1;

    if (cached < 0)
    {
        const char* env = getenv("ACK_MCG_VERIFY");
        cached = (env && env[0] && strcmp(env, "0") != 0) ? 1 : 0;
    }
    return cached != 0;
}

static bool hregs_conflict(const struct hreg* a, const struct hreg* b)
{
    int i;

    if (a == b)
        return true;
    if (a->is_stacked || b->is_stacked)
        return false;
    for (i = 0; i < a->aliases.count; i++)
        if (a->aliases.item[i] == b)
            return true;
    for (i = 0; i < b->aliases.count; i++)
        if (b->aliases.item[i] == a)
            return true;
    return false;
}

static void check_assignment(const char* stage, const struct basicblock* bb,
    const struct hop* hop, const char* which, const register_assignment_t* regs)
{
    int i, j;

    for (i = 0; i < regs->count; i++)
    {
        struct hreg* hi = regs->item[i].left;
        struct vreg* vi = regs->item[i].right;

        if (!hi || !vi)
            fatal("mcg verify (%s) %s %s: NULL entry in %s",
                stage, current_proc->name, bb->name, which);
        if (hi->is_stacked && hi->offset < 0)
            fatal("mcg verify (%s) %s %s: stacked hreg %s has negative offset %d in %s",
                stage, current_proc->name, bb->name, hi->id, hi->offset, which);

        for (j = i + 1; j < regs->count; j++)
        {
            struct hreg* hj = regs->item[j].left;
            struct vreg* vj = regs->item[j].right;

            if (vi != vj && hregs_conflict(hi, hj))
                fatal("mcg verify (%s) %s %s hop %d: aliasing %s (%s for %%%d, %s for %%%d)",
                    stage, current_proc->name, bb->name,
                    hop ? hop->id : -1, which,
                    hi->id, vi->id, hj->id, vj->id);
        }
    }
}

void mcg_verify_cfg(const char* stage)
{
    int i, j;

    if (!verify_enabled())
        return;

    if (!current_proc || !current_proc->entry)
        fatal("mcg verify (%s): missing procedure entry", stage);
    if (dominance.preorder.count <= 0)
        fatal("mcg verify (%s) %s: empty preorder", stage, current_proc->name);
    if (dominance.preorder.item[0] != current_proc->entry)
        fatal("mcg verify (%s) %s: preorder[0] is not entry", stage, current_proc->name);

    for (i = 0; i < dominance.preorder.count; i++)
    {
        struct basicblock* bb = dominance.preorder.item[i];
        if (!bb || !bb->name)
            fatal("mcg verify (%s) %s: NULL block at preorder[%d]",
                stage, current_proc->name, i);

        for (j = i + 1; j < dominance.preorder.count; j++)
            if (dominance.preorder.item[j] == bb)
                fatal("mcg verify (%s) %s: duplicate block %s in preorder",
                    stage, current_proc->name, bb->name);

        for (j = 0; j < bb->nexts.count; j++)
        {
            struct basicblock* succ = bb->nexts.item[j];
            if (!succ)
                fatal("mcg verify (%s) %s %s: NULL successor",
                    stage, current_proc->name, bb->name);
            if (!array_contains(&dominance.preorder, succ))
                fatal("mcg verify (%s) %s %s: successor %s not in preorder",
                    stage, current_proc->name, bb->name, succ->name);
            if (!array_contains(&succ->prevs, bb))
                fatal("mcg verify (%s) %s %s: successor %s missing back-edge",
                    stage, current_proc->name, bb->name, succ->name);
            if (bb->nexts.count > 1 && succ->prevs.count > 1)
                fatal("mcg verify (%s) %s: unsplit critical edge %s -> %s",
                    stage, current_proc->name, bb->name, succ->name);
        }

        for (j = 0; j < bb->prevs.count; j++)
        {
            struct basicblock* pred = bb->prevs.item[j];
            if (!pred)
                fatal("mcg verify (%s) %s %s: NULL predecessor",
                    stage, current_proc->name, bb->name);
            if (!array_contains(&dominance.preorder, pred))
                fatal("mcg verify (%s) %s %s: predecessor %s not in preorder",
                    stage, current_proc->name, bb->name, pred->name);
            if (!array_contains(&pred->nexts, bb))
                fatal("mcg verify (%s) %s %s: predecessor %s missing forward edge",
                    stage, current_proc->name, bb->name, pred->name);
        }
    }
}

struct ssa_check_ctx
{
    const char* stage;
    struct basicblock* bb;
};

static bool verify_ir_cb(struct ir* ir, void* user)
{
    struct ssa_check_ctx* ctx = user;
    int i;

    if (!ir)
        fatal("mcg verify (%s) %s %s: NULL IR node",
            ctx->stage, current_proc->name, ctx->bb->name);

    if (ir->opcode == IR_BLOCK)
    {
        if (!ir->u.bvalue || !ir->u.bvalue->name)
            fatal("mcg verify (%s) %s %s: IR_BLOCK with NULL target",
                ctx->stage, current_proc->name, ctx->bb->name);
    }
    else if (ir->opcode == IR_PHI)
    {
        for (i = 0; i < ir->u.phivalue.count; i++)
        {
            struct basicblock* pred = ir->u.phivalue.item[i].left;
            struct ir* val = ir->u.phivalue.item[i].right;
            if (!pred || !val)
                fatal("mcg verify (%s) %s %s: NULL entry in IR_PHI",
                    ctx->stage, current_proc->name, ctx->bb->name);
            if (!array_contains(&ctx->bb->prevs, pred))
                fatal("mcg verify (%s) %s %s: IR_PHI predecessor %s not in bb->prevs",
                    ctx->stage, current_proc->name, ctx->bb->name, pred->name);
        }
    }
    return false;
}

void mcg_verify_ssa(const char* stage)
{
    int i, j;

    if (!verify_enabled())
        return;

    mcg_verify_cfg(stage);

    for (i = 0; i < dominance.preorder.count; i++)
    {
        struct basicblock* bb = dominance.preorder.item[i];
        struct ssa_check_ctx ctx;

        ctx.stage = stage;
        ctx.bb = bb;
        for (j = 0; j < bb->irs.count; j++)
        {
            struct ir* ir = bb->irs.item[j];
            if (!ir)
                fatal("mcg verify (%s) %s %s: NULL IR at index %d",
                    stage, current_proc->name, bb->name, j);
            ir_walk(ir, verify_ir_cb, &ctx);
        }
    }
}

void mcg_verify_liveness(const char* stage)
{
    int i, j;

    if (!verify_enabled())
        return;

    for (i = 0; i < dominance.preorder.count; i++)
    {
        struct basicblock* bb = dominance.preorder.item[i];

        for (j = 0; j < bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];
            if (!hop)
                fatal("mcg verify (%s) %s %s: NULL hop at index %d",
                    stage, current_proc->name, bb->name, j);
            if (hop->bb != bb)
                fatal("mcg verify (%s) %s %s: hop %d points to wrong block",
                    stage, current_proc->name, bb->name, hop->id);
        }

        for (j = 0; j < bb->liveins.count; j++)
            if (!bb->liveins.item[j])
                fatal("mcg verify (%s) %s %s: NULL livein vreg",
                    stage, current_proc->name, bb->name);

        for (j = 0; j < bb->liveouts.count; j++)
            if (!bb->liveouts.item[j])
                fatal("mcg verify (%s) %s %s: NULL liveout vreg",
                    stage, current_proc->name, bb->name);

        for (j = 0; j < bb->phis.count; j++)
        {
            struct vreg* vreg = bb->phis.item[j].left;
            struct phi* phi = bb->phis.item[j].right;
            if (!vreg || !phi || !phi->prev || !phi->ir || !phi->ir->result)
                fatal("mcg verify (%s) %s %s: malformed phi entry %d",
                    stage, current_proc->name, bb->name, j);
            if (!array_contains(&bb->prevs, phi->prev))
                fatal("mcg verify (%s) %s %s: phi predecessor %s not in prevs",
                    stage, current_proc->name, bb->name, phi->prev->name);
        }
    }
}

void mcg_verify_regalloc(const char* stage)
{
    int i, j, k;

    if (!verify_enabled())
        return;

    for (i = 0; i < dominance.preorder.count; i++)
    {
        struct basicblock* bb = dominance.preorder.item[i];

        check_assignment(stage, bb, NULL, "bb->regsin", &bb->regsin);
        for (j = 0; j < bb->liveins.count; j++)
        {
            struct vreg* v = bb->liveins.item[j];
            if (!pmap_findright(&bb->regsin, v))
                fatal("mcg verify (%s) %s %s: livein %%%d has no hreg in bb->regsin",
                    stage, current_proc->name, bb->name, v->id);
        }

        for (j = 0; j < bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];
            if (!hop || hop->bb != bb)
                fatal("mcg verify (%s) %s %s: invalid hop at index %d",
                    stage, current_proc->name, bb->name, j);

            check_assignment(stage, bb, hop, "hop->regsin", &hop->regsin);
            check_assignment(stage, bb, hop, "hop->regsout", &hop->regsout);

            for (k = 0; k < hop->ins.count; k++)
            {
                struct vreg* v = hop->ins.item[k];
                if (!pmap_findright(&hop->regsin, v))
                    fatal("mcg verify (%s) %s %s hop %d: input %%%d unallocated",
                        stage, current_proc->name, bb->name, hop->id, v->id);
            }
            for (k = 0; k < hop->outs.count; k++)
            {
                struct vreg* v = hop->outs.item[k];
                if (!pmap_findright(&hop->regsout, v))
                    fatal("mcg verify (%s) %s %s hop %d: output %%%d unallocated",
                        stage, current_proc->name, bb->name, hop->id, v->id);
            }
            for (k = 0; k < hop->throughs.count; k++)
            {
                struct vreg* v = hop->throughs.item[k];
                if (!pmap_findright(&hop->regsin, v) || !pmap_findright(&hop->regsout, v))
                    fatal("mcg verify (%s) %s %s hop %d: through %%%d unallocated",
                        stage, current_proc->name, bb->name, hop->id, v->id);
            }

            for (k = 0; k < hop->insels.count; k++)
            {
                struct insel* insel = hop->insels.item[k];
                if (insel->type == INSEL_VREG)
                {
                    struct vreg* v = insel->u.vreg;
                    struct hreg* h = pmap_findright(&hop->regsin, v);
                    if (!h)
                        h = pmap_findright(&hop->regsout, v);
                    if (!h || !h->brd)
                        fatal("mcg verify (%s) %s %s hop %d: INSEL_VREG %%%d not in physical hreg",
                            stage, current_proc->name, bb->name, hop->id, v ? v->id : -1);
                }
                else if (insel->type == INSEL_ST_OFFSET)
                {
                    struct hreg* h = insel->u.hreg;
                    if (!h || !h->is_stacked || h->offset < 0)
                        fatal("mcg verify (%s) %s %s hop %d: invalid INSEL_ST_OFFSET hreg",
                            stage, current_proc->name, bb->name, hop->id);
                }
            }
        }
    }
}

/* vim: set sw=4 ts=4 expandtab : */
