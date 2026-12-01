/* Headerless, sized allocation for the historical A68 compiler's image
 * generator. Its dump/restore format copies allocated object bytes and
 * identifies pointers by translating an entire heap by a fixed offset.
 * A malloc header between each object violates that image contract.
 *
 * The EM 2/4 bootstrap preserves the historical six-byte relocation unit while
 * keeping arena offsets pointer-sized.
 *
 * Free blocks store their list administration in the released object, as
 * ACK Pascal's historical sized allocator did. Allocated objects have no
 * hidden headers. This compiler allocator is not installed as libpascal.
 */
#include <stddef.h>
#include <stdint.h>
#include <limits.h>
#include "pc.h"
#include "em_abs.h"

#ifndef ACK_A68_HEAP_SIZE
#define ACK_A68_HEAP_SIZE (8UL * 1024UL * 1024UL)
#endif

struct freeblock {
    struct freeblock *next;
    unsigned size;
};

static union {
    struct freeblock align;
    /* Each C array bound fits an unsigned EM word. The complete object and
     * its byte offsets use the four-byte pointer address space. */
    unsigned char pages[(ACK_A68_HEAP_SIZE + 1023UL) / 1024UL][1024];
} arena;
#define ARENA_BYTES ((unsigned char *)&arena)
typedef char freeblock_must_be_six_bytes[sizeof(struct freeblock) == 6 ? 1 : -1];
static uintptr_t used;
static struct freeblock *freeblocks;

static unsigned rounded(int n, int error)
{
    unsigned unit = sizeof(struct freeblock);
    unsigned size;

    if (n < 0 || (unsigned)n > ACK_A68_HEAP_SIZE - unit) {
        _trp(error);
        return 0;
    }
    size = n ? n : 1;
    return ((size + unit - 1) / unit) * unit;
}

void _c68new(int n, void **ptr)
{
    unsigned size = rounded(n, EHEAP), i;
    struct freeblock **link = &freeblocks, *block;
    unsigned char *p;

    if (!size)
        return;
    while ((block = *link) != NULL) {
        if (block->size >= size) {
            block->size -= size;
            p = (unsigned char *)block + block->size;
            if (!block->size)
                *link = block->next;
            goto initialize;
        }
        link = &block->next;
    }
    if (size > ACK_A68_HEAP_SIZE - used) {
        _trp(EHEAP);
        return;
    }
    p = ARENA_BYTES + used;
    used += size;
initialize:
    /* Preserve the historical allocator's deterministic undefined pattern. */
    for (i = 0; i < size / sizeof(int); ++i)
        ((int *)p)[i] = -32767 - 1;
    *ptr = p;
}

void _c68dis(int n, void **ptr)
{
    unsigned size = rounded(n, EFREE);
    uintptr_t offset;
    uintptr_t address = (uintptr_t)*ptr, base = (uintptr_t)ARENA_BYTES;
    struct freeblock **link = &freeblocks, *previous = NULL, *next, *block;

    if (!size)
        return;
    if (address < base || address - base >= used) {
        _trp(EFREE);
        return;
    }
    offset = address - base;
    if (offset % sizeof(struct freeblock) || size > used - offset) {
        _trp(EFREE);
        return;
    }
    block = (struct freeblock *)(ARENA_BYTES + offset);
    while ((next = *link) != NULL && next < block) {
        previous = next;
        link = &next->next;
    }
    if ((next && (unsigned char *)block + size > (unsigned char *)next)
            || (previous && (unsigned char *)previous + previous->size
                > (unsigned char *)block)) {
        _trp(EFREE);
        return;
    }
    block->size = size;
    block->next = next;
    *link = block;
    if (next && (unsigned char *)block + size == (unsigned char *)next
            && (unsigned long)block->size + next->size <= UINT_MAX) {
        block->size += next->size;
        block->next = next->next;
    }
    if (previous && (unsigned char *)previous + previous->size
            == (unsigned char *)block
            && (unsigned long)previous->size + block->size <= UINT_MAX) {
        previous->size += block->size;
        previous->next = block->next;
    }
    *ptr = NULL;
}
