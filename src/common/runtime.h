/* PowerShot port additions, 2026-12-09. GPL-2.0-or-later. */
#ifndef MF_RUNTIME_H
#define MF_RUNTIME_H
#include <stddef.h>
#include <stdint.h>
#include "fos.h"

struct mf_memory {
    size_t live, peak, limit, largest;
    unsigned allocations, failures;
    size_t live_charged,peak_charged,largest_charged,block_limit;
    unsigned live_blocks;
};
extern struct mf_memory mf_memory;
void *mf_alloc(int size);
void mf_free(void *p);
size_t mf_allocation_charge(size_t payload);

#define MF_STATE_BYTES 512
struct mf_state {
    uint32_t generation;
    int settings[FS_COUNT];
    struct fos_roll roll;
};
void mf_state_encode(const struct mf_state *s, uint8_t out[MF_STATE_BYTES]);
int mf_state_decode(struct mf_state *s, const uint8_t *in, size_t size, int nfilms);
/* Returns newest valid slot, or -1. Serial comparison permits generation wrap. */
int mf_state_choose(const uint8_t *a, size_t na, const uint8_t *b, size_t nb,
                    struct mf_state *out, int nfilms);
uint32_t mf_crc32(const uint8_t *p, size_t n);
#endif
