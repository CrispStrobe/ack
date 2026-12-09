#include "mcg.h"

/* Dense bitset helpers for O(V * W) liveness analysis. */

static inline void bs_set(uint32_t* bs, int idx)
{
    bs[idx >> 5] |= (uint32_t)1u << (idx & 31);
}

static inline void bs_clr(uint32_t* bs, int idx)
{
    bs[idx >> 5] &= ~((uint32_t)1u << (idx & 31));
}

static inline bool bs_get(const uint32_t* bs, int idx)
{
    return (bs[idx >> 5] & ((uint32_t)1u << (idx & 31))) != 0;
}

#define BS_APPEND_TO_ARRAY(dst_ptr, bs_ptr, nwords, map_ptr, nvr) do { \
    int _w; \
    for (_w = 0; _w < (nwords); _w++) { \
        uint32_t _bits = (bs_ptr)[_w]; \
        while (_bits) { \
            uint32_t _lsb = _bits & (uint32_t)(-(int32_t)_bits); \
            int _bit = 0; \
            uint32_t _t = _lsb; \
            while (_t > 1) { _t >>= 1; _bit++; } \
            { \
                int _idx = (_w << 5) + _bit; \
                if (_idx < (nvr) && (map_ptr)[_idx]) \
                    array_append((dst_ptr), (map_ptr)[_idx]); \
            } \
            _bits ^= _lsb; \
        } \
    } \
} while (0)

void pass_live_vreg_analysis(void)
{
    int nblocks = dominance.postorder.count;
    int i, j, k;
    int nglobal = 0;
    int gwords;
    ARRAYOF(struct vreg) globals = {0};
    ARRAYOF(struct vreg) local_vregs = {0};
    uint32_t* gen = NULL;
    uint32_t* kill = NULL;
    uint32_t* in = NULL;
    uint32_t* out = NULL;
    uint32_t* cur = NULL;
    uint32_t* tmp = NULL;
    int cur_words = 0;
    bool finished;

    if (nblocks == 0)
        return;

    /* Pass 1: reset marks and index blocks. */
    for (i = 0; i < nblocks; i++)
    {
        struct basicblock* bb = dominance.postorder.item[i];
        bb->live_idx = i;
        bb->liveins.count = 0;
        bb->liveouts.count = 0;

        for (j = 0; j < bb->phis.count; j++)
        {
            bb->phis.item[j].left->live_def_bb = -1;
            bb->phis.item[j].left->live_gid = -1;
            bb->phis.item[j].right->ir->result->live_def_bb = -1;
            bb->phis.item[j].right->ir->result->live_gid = -1;
        }
        for (j = 0; j < bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];
            for (k = 0; k < hop->ins.count; k++)
            {
                hop->ins.item[k]->live_def_bb = -1;
                hop->ins.item[k]->live_gid = -1;
            }
            for (k = 0; k < hop->outs.count; k++)
            {
                hop->outs.item[k]->live_def_bb = -1;
                hop->outs.item[k]->live_gid = -1;
            }
            for (k = 0; k < hop->throughs.count; k++)
            {
                hop->throughs.item[k]->live_def_bb = -1;
                hop->throughs.item[k]->live_gid = -1;
            }
        }
    }

    /* Pass 2: identify cross-block (global) vregs: any vreg referenced by a
     * phi or read in a block before being defined in that block.  Purely
     * block-local vregs can never appear in bb->liveins or bb->liveouts, so
     * excluding them keeps bitset memory tiny even for 30,000-block CFGs.
     */
    for (i = 0; i < nblocks; i++)
    {
        struct basicblock* bb = dominance.postorder.item[i];

        for (j = 0; j < bb->phis.count; j++)
        {
            struct vreg* lhs = bb->phis.item[j].left;
            struct vreg* rhs = bb->phis.item[j].right->ir->result;
            lhs->live_def_bb = i;
            if (lhs->live_gid < 0)
            {
                lhs->live_gid = nglobal++;
                array_append(&globals, lhs);
            }
            if (rhs->live_gid < 0)
            {
                rhs->live_gid = nglobal++;
                array_append(&globals, rhs);
            }
        }
        for (j = 0; j < bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];
            for (k = 0; k < hop->ins.count; k++)
            {
                struct vreg* v = hop->ins.item[k];
                if (v->live_def_bb != i && v->live_gid < 0)
                {
                    v->live_gid = nglobal++;
                    array_append(&globals, v);
                }
            }
            for (k = 0; k < hop->outs.count; k++)
                hop->outs.item[k]->live_def_bb = i;
        }
    }

    gwords = (nglobal + 31) >> 5;
    if (gwords > 0)
    {
        gen  = calloc((size_t)nblocks * gwords, sizeof(uint32_t));
        kill = calloc((size_t)nblocks * gwords, sizeof(uint32_t));
        in   = calloc((size_t)nblocks * gwords, sizeof(uint32_t));
        out  = calloc((size_t)nblocks * gwords, sizeof(uint32_t));

        /* Populate block-level gen/kill and preload phi outputs. */
        for (i = 0; i < nblocks; i++)
        {
            struct basicblock* bb = dominance.postorder.item[i];
            uint32_t* g = gen + (size_t)i * gwords;
            uint32_t* kl = kill + (size_t)i * gwords;

            for (j = bb->hops.count - 1; j >= 0; j--)
            {
                struct hop* hop = bb->hops.item[j];
                for (k = 0; k < hop->outs.count; k++)
                {
                    int gid = hop->outs.item[k]->live_gid;
                    if (gid >= 0)
                    {
                        bs_clr(g, gid);
                        bs_set(kl, gid);
                    }
                }
                for (k = 0; k < hop->ins.count; k++)
                {
                    int gid = hop->ins.item[k]->live_gid;
                    if (gid >= 0)
                        bs_set(g, gid);
                }
            }

            for (j = 0; j < bb->phis.count; j++)
            {
                struct vreg* vreg = bb->phis.item[j].left;
                struct phi* phi = bb->phis.item[j].right;
                struct vreg* pv = phi->ir->result;

                bs_clr(g, vreg->live_gid);
                bs_set(kl, vreg->live_gid);

                assert(array_contains(&bb->prevs, phi->prev));
                bs_set(out + (size_t)phi->prev->live_idx * gwords, pv->live_gid);
            }
        }

        /* Fixed-point iteration over block-level bitsets only. */
        do
        {
            finished = true;
            tracef('L', "L: beginning liveness pass\n");

            for (i = 0; i < nblocks; i++)
            {
                struct basicblock* bb = dominance.postorder.item[i];
                const uint32_t* g = gen + (size_t)i * gwords;
                const uint32_t* kl = kill + (size_t)i * gwords;
                uint32_t* bi = in + (size_t)i * gwords;
                const uint32_t* bo = out + (size_t)i * gwords;
                int w;

                for (w = 0; w < gwords; w++)
                {
                    uint32_t nw = g[w] | (bo[w] & ~kl[w]);
                    if ((nw & ~bi[w]) != 0)
                    {
                        bi[w] |= nw;
                        finished = false;
                    }
                }

                for (j = 0; j < bb->prevs.count; j++)
                {
                    struct basicblock* prev = bb->prevs.item[j];
                    uint32_t* po = out + (size_t)prev->live_idx * gwords;
                    for (w = 0; w < gwords; w++)
                    {
                        if ((bi[w] & ~po[w]) != 0)
                        {
                            po[w] |= bi[w];
                            finished = false;
                        }
                    }
                }
            }
        }
        while (!finished);
    }

    /* Materialize bb->liveins, bb->liveouts, and per-hop hop->throughs once.
     * Each block assigns temporary local bit indices [nglobal .. ntotal-1]
     * to its own block-local vregs, reusing one small bitset buffer.
     */
    for (i = 0; i < nblocks; i++)
    {
        struct basicblock* bb = dominance.postorder.item[i];
        int ntotal = nglobal;
        int w;

        local_vregs.count = 0;
        if (gwords > 0)
        {
            const uint32_t* bi = in + (size_t)i * gwords;
            const uint32_t* bo = out + (size_t)i * gwords;
            BS_APPEND_TO_ARRAY(&bb->liveins, bi, gwords, globals.item, nglobal);
            BS_APPEND_TO_ARRAY(&bb->liveouts, bo, gwords, globals.item, nglobal);
        }

        /* Assign temporary indices to block-local vregs in this block. */
        for (j = 0; j < bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];
            for (k = 0; k < hop->ins.count; k++)
            {
                struct vreg* v = hop->ins.item[k];
                if (v->live_gid < 0)
                {
                    v->live_gid = ntotal++;
                    array_append(&local_vregs, v);
                }
            }
            for (k = 0; k < hop->outs.count; k++)
            {
                struct vreg* v = hop->outs.item[k];
                if (v->live_gid < 0)
                {
                    v->live_gid = ntotal++;
                    array_append(&local_vregs, v);
                }
            }
            for (k = 0; k < hop->throughs.count; k++)
            {
                struct vreg* v = hop->throughs.item[k];
                if (v->live_gid < 0)
                {
                    v->live_gid = ntotal++;
                    array_append(&local_vregs, v);
                }
            }
        }

        w = (ntotal + 31) >> 5;
        if (w > cur_words)
        {
            cur = realloc(cur, (size_t)w * sizeof(uint32_t));
            tmp = realloc(tmp, (size_t)w * sizeof(uint32_t));
            cur_words = w;
        }
        if (w > 0)
        {
            memset(cur, 0, (size_t)w * sizeof(uint32_t));
            if (gwords > 0)
                memcpy(cur, out + (size_t)i * gwords, (size_t)gwords * sizeof(uint32_t));

            for (j = bb->hops.count - 1; j >= 0; j--)
            {
                struct hop* hop = bb->hops.item[j];
                int mw;

                for (k = 0; k < hop->outs.count; k++)
                    bs_clr(cur, hop->outs.item[k]->live_gid);

                /* Preserve any pre-seeded hop->throughs without duplicates. */
                {
                    const uint32_t* src = cur;
                    if (hop->throughs.count > 0)
                    {
                        memcpy(tmp, cur, (size_t)w * sizeof(uint32_t));
                        for (k = 0; k < hop->throughs.count; k++)
                            bs_clr(tmp, hop->throughs.item[k]->live_gid);
                        src = tmp;
                    }
                    for (mw = 0; mw < w; mw++)
                    {
                        uint32_t bits = src[mw];
                        while (bits)
                        {
                            uint32_t lsb = bits & (uint32_t)(-(int32_t)bits);
                            int bit = 0;
                            uint32_t t = lsb;
                            int idx;
                            while (t > 1) { t >>= 1; bit++; }
                            idx = (mw << 5) + bit;
                            if (idx < nglobal)
                                array_append(&hop->throughs, globals.item[idx]);
                            else if (idx < ntotal)
                                array_append(&hop->throughs, local_vregs.item[idx - nglobal]);
                            bits ^= lsb;
                        }
                    }
                }

                for (k = 0; k < hop->ins.count; k++)
                    bs_set(cur, hop->ins.item[k]->live_gid);
            }
        }

        /* Reset temporary local indices so next block sees -1. */
        for (j = 0; j < local_vregs.count; j++)
            local_vregs.item[j]->live_gid = -1;
    }

    free(globals.item);
    free(local_vregs.item);
    free(gen);
    free(kill);
    free(in);
    free(out);
    free(cur);
    free(tmp);

    //assert(cfg.entry->liveins.count == 0);
}

/* vim: set sw=4 ts=4 expandtab : */

