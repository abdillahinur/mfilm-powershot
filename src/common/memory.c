/* Bounded, accounted allocations shared by host and CHDK. GPL-2.0-or-later. */
#include "runtime.h"
#include <stdlib.h>
#ifdef MF_PROFILE
#include "mf_profile.h"
#endif

struct mf_memory mf_memory;
/* malloc alignment survives the accounting header on ARM and desktop. */
union header { struct { size_t size; } value; long double align; void *ptr; };
size_t mf_allocation_charge(size_t payload) { return payload>(size_t)-1-sizeof(union header)?(size_t)-1:payload+sizeof(union header); }

void *mf_alloc(int size)
{
    if (size <= 0) return NULL;
    size_t n = (size_t)size;
    size_t charge=mf_allocation_charge(n);
    if (n > (size_t)-1 - sizeof(union header) || n > (size_t)-1 - mf_memory.live ||
        charge>(size_t)-1-mf_memory.live_charged ||
        (mf_memory.limit && (mf_memory.live_charged > mf_memory.limit || charge > mf_memory.limit - mf_memory.live_charged)) ||
        (mf_memory.block_limit&&charge>mf_memory.block_limit)) {
        mf_memory.failures++;
#ifdef MF_PROFILE
        mf_memory_observe(n,charge,0);
#endif
        return NULL;
    }
    union header *h = malloc(sizeof(*h) + n);
    if (!h) {
        mf_memory.failures++;
#ifdef MF_PROFILE
        mf_memory_observe(n,charge,0);
#endif
        return NULL;
    }
    h->value.size = n;
    mf_memory.live += n;
    mf_memory.live_charged+=charge; mf_memory.live_blocks++;
    if(mf_memory.live_charged>mf_memory.peak_charged) mf_memory.peak_charged=mf_memory.live_charged;
    if(charge>mf_memory.largest_charged) mf_memory.largest_charged=charge;
    if (mf_memory.live > mf_memory.peak) mf_memory.peak = mf_memory.live;
    if (n > mf_memory.largest) mf_memory.largest = n;
    mf_memory.allocations++;
#ifdef MF_PROFILE
    mf_memory_observe(n,charge,1);
#endif
    return h + 1;
}

void mf_free(void *p)
{
    if (!p) return;
    union header *h = (union header *)p - 1;
    mf_memory.live -= h->value.size;
    mf_memory.live_charged-=mf_allocation_charge(h->value.size); mf_memory.live_blocks--;
    free(h);
}
