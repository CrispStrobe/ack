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

static void record_vreg_range(struct vreg* v, int* min_id, int* max_id)
{
    if (v->id < *min_id)
        *min_id = v->id;
    if (v->id > *max_id)
        *max_id = v->id;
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
    int min_id = 0x7fffffff;
    int max_id = -1;
    int i, j, k;
    int nvregs, words;
    struct vreg** by_idx;
    uint32_t* gen;
    uint32_t* kill;
    uint32_t* in;
    uint32_t* out;
    uint32_t* cur;
    uint32_t* tmp;
    bool finished;

    if (nblocks == 0)
        return;

    /* Index all blocks in dominance.postorder and find vreg ID range. */
    for (i = 0; i < nblocks; i++)
    {
        struct basicblock* bb = dominance.postorder.item[i];
        bb->live_idx = i;
        bb->liveins.count = 0;
        bb->liveouts.count = 0;

        for (j = 0; j < bb->phis.count; j++)
        {
            record_vreg_range(bb->phis.item[j].left, &min_id, &max_id);
            record_vreg_range(bb->phis.item[j].right->ir->result, &min_id, &max_id);
        }
        for (j = 0; j < bb->hops.count; j++)
        {
            struct hop* hop = bb->hops.item[j];
            for (k = 0; k < hop->ins.count; k++)
                record_vreg_range(hop->ins.item[k], &min_id, &max_id);
            for (k = 0; k < hop->outs.count; k++)
                record_vreg_range(hop->outs.item[k], &min_id, &max_id);
            for (k = 0; k < hop->throughs.count; k++)
                record_vreg_range(hop->throughs.item[k], &min_id, &max_id);
        }
    }

    if (max_id < min_id)
        return;

    nvregs = max_id - min_id + 1;
    words = (nvregs + 31) >> 5;

    by_idx = calloc(nvregs, sizeof(*by_idx));
    gen  = calloc((size_t)nblocks * words, sizeof(uint32_t));
    kill = calloc((size_t)nblocks * words, sizeof(uint32_t));
    in   = calloc((size_t)nblocks * words, sizeof(uint32_t));
    out  = calloc((size_t)nblocks * words, sizeof(uint32_t));
    cur  = calloc(words, sizeof(uint32_t));
    tmp  = calloc(words, sizeof(uint32_t));

    /* Preload phi outputs into predecessor liveouts, and populate by_idx / gen / kill. */
    for (i = 0; i < nblocks; i++)
    {
        struct basicblock* bb = dominance.postorder.item[i];
        uint32_t* g = gen + (size_t)i * words;
        uint32_t* kl = kill + (size_t)i * words;

        /* Backward summary of hops: gen = upward-exposed uses, kill = defs. */
        for (j = bb->hops.count - 1; j >= 0; j--)
        {
            struct hop* hop = bb->hops.item[j];
            for (k = 0; k < hop->outs.count; k++)
            {
                struct vreg* v = hop->outs.item[k];
                int idx = v->id - min_id;
                by_idx[idx] = v;
                bs_clr(g, idx);
                bs_set(kl, idx);
            }
            for (k = 0; k < hop->ins.count; k++)
            {
                struct vreg* v = hop->ins.item[k];
                int idx = v->id - min_id;
                by_idx[idx] = v;
                bs_set(g, idx);
            }
            for (k = 0; k < hop->throughs.count; k++)
            {
                struct vreg* v = hop->throughs.item[k];
                by_idx[v->id - min_id] = v;
            }
        }

        for (j = 0; j < bb->phis.count; j++)
        {
            struct vreg* vreg = bb->phis.item[j].left;
            struct phi* phi = bb->phis.item[j].right;
            struct vreg* pv = phi->ir->result;
            int idx = vreg->id - min_id;
            int pidx = pv->id - min_id;

            by_idx[idx] = vreg;
            by_idx[pidx] = pv;
            bs_clr(g, idx);
            bs_set(kl, idx);

            assert(array_contains(&bb->prevs, phi->prev));
            bs_set(out + (size_t)phi->prev->live_idx * words, pidx);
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
            const uint32_t* g = gen + (size_t)i * words;
            const uint32_t* kl = kill + (size_t)i * words;
            uint32_t* bi = in + (size_t)i * words;
            const uint32_t* bo = out + (size_t)i * words;
            int w;

            for (w = 0; w < words; w++)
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
                uint32_t* po = out + (size_t)prev->live_idx * words;
                for (w = 0; w < words; w++)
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

    /* Materialize bb->liveins, bb->liveouts, and hop->throughs once. */
    for (i = 0; i < nblocks; i++)
    {
        struct basicblock* bb = dominance.postorder.item[i];
        const uint32_t* bi = in + (size_t)i * words;
        const uint32_t* bo = out + (size_t)i * words;

        BS_APPEND_TO_ARRAY(&bb->liveins, bi, words, by_idx, nvregs);
        BS_APPEND_TO_ARRAY(&bb->liveouts, bo, words, by_idx, nvregs);

        memcpy(cur, bo, (size_t)words * sizeof(uint32_t));
        for (j = bb->hops.count - 1; j >= 0; j--)
        {
            struct hop* hop = bb->hops.item[j];

            for (k = 0; k < hop->outs.count; k++)
                bs_clr(cur, hop->outs.item[k]->id - min_id);

            /* Preserve any pre-seeded hop->throughs without duplicates. */
            if (hop->throughs.count == 0)
            {
                BS_APPEND_TO_ARRAY(&hop->throughs, cur, words, by_idx, nvregs);
            }
            else
            {
                memcpy(tmp, cur, (size_t)words * sizeof(uint32_t));
                for (k = 0; k < hop->throughs.count; k++)
                    bs_clr(tmp, hop->throughs.item[k]->id - min_id);
                BS_APPEND_TO_ARRAY(&hop->throughs, tmp, words, by_idx, nvregs);
            }

            for (k = 0; k < hop->ins.count; k++)
                bs_set(cur, hop->ins.item[k]->id - min_id);
        }
    }

    free(by_idx);
    free(gen);
    free(kill);
    free(in);
    free(out);
    free(cur);
    free(tmp);

    //assert(cfg.entry->liveins.count == 0);
}

/* vim: set sw=4 ts=4 expandtab : */

