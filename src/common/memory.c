/* Bounded, accounted allocations shared by host and CHDK. GPL-2.0-or-later. */
#include "runtime.h"
#include <stdlib.h>

struct mf_memory mf_memory;
/* malloc alignment survives the accounting header on ARM and desktop. */
union header { struct { size_t size; } value; long double align; void *ptr; };

void *mf_alloc(int size)
{
    if (size <= 0) return NULL;
    size_t n = (size_t)size;
    if (n > (size_t)-1 - sizeof(union header) || n > (size_t)-1 - mf_memory.live ||
        (mf_memory.limit && (mf_memory.live > mf_memory.limit || n > mf_memory.limit - mf_memory.live))) {
        mf_memory.failures++;
        return NULL;
    }
    union header *h = malloc(sizeof(*h) + n);
    if (!h) { mf_memory.failures++; return NULL; }
    h->value.size = n;
    mf_memory.live += n;
    if (mf_memory.live > mf_memory.peak) mf_memory.peak = mf_memory.live;
    if (n > mf_memory.largest) mf_memory.largest = n;
    mf_memory.allocations++;
    return h + 1;
}

void mf_free(void *p)
{
    if (!p) return;
    union header *h = (union header *)p - 1;
    mf_memory.live -= h->value.size;
    free(h);
}
