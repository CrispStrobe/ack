#ifndef BASICBLOCK_H
#define BASICBLOCK_H

struct phi
{
    struct basicblock* prev; /* Predecessor that this phi is referring to */
    struct ir* ir;           /* IR of variable definition */
};

/* A block that was merged into another one by the trivial-block pass.  The
 * name survives because data (a switch descriptor block) can still refer to
 * it, so the emitter prints it as an extra label. */

struct blockalias
{
    const char* name;
    struct basicblock* block;
};

struct basicblock
{
    const char* name;
    ARRAYOF(struct em) ems;
    ARRAYOF(struct ir) irs;
    ARRAYOF(struct hop) hops;

    ARRAYOF(struct blockalias) aliases;

    ARRAYOF(struct basicblock) prevs;
    ARRAYOF(struct basicblock) nexts;
    int order; /* used by dominance graph code */
    struct basicblock* idom;
    ARRAYOF(struct basicblock) dom_children;
    ARRAYOF(struct basicblock) dom_frontier;
    int visit_mark;
    int live_idx;

    PMAPOF(struct vreg, struct phi) phis;

    /* Used by liveness calculation. */
    ARRAYOF(struct vreg) liveins;
    ARRAYOF(struct vreg) liveouts;

    /* Register assignments on entry and exit. */
    register_assignment_t regsin;
    register_assignment_t* regsout; /* points at regsout of the last insn. */

    bool is_fake : 1;
    bool is_root : 1;
    bool is_terminated : 1;
};

extern void bb_init(void);
extern struct basicblock* bb_get(const char* name);
extern void bb_alias(struct basicblock* block, const char* name);

#endif

/* vim: set sw=4 ts=4 expandtab : */

