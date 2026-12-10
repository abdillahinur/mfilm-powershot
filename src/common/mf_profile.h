/* Bounded allocation/stage telemetry. GPL-2.0-or-later. */
#ifndef MF_PROFILE_H
#define MF_PROFILE_H
#include <stddef.h>
#define MF_PROFILE_STAGES 48
struct mf_stage_memory {
    const char *name;
    size_t peak_payload,peak_charged,largest_request,largest_charge;
    unsigned allocations,failures;
};
extern struct mf_stage_memory mf_stages[MF_PROFILE_STAGES];
extern unsigned mf_stage_count,mf_current_stage;
void mf_memory_stage(const char *name);
void mf_memory_observe(size_t request,size_t charge,int allocated);
/* Host implementation writes a local report, never a camera path. */
void mf_profile_save(const char *path);
#endif
