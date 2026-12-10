/* Fixed-size stage records; no heap allocation by the profiler. GPL-2.0-or-later. */
#include "runtime.h"
#include "mf_profile.h"
#include <string.h>
struct mf_stage_memory mf_stages[MF_PROFILE_STAGES];
unsigned mf_stage_count,mf_current_stage;
static void peak(void)
{
    struct mf_stage_memory *s=&mf_stages[mf_current_stage];
    if(mf_memory.live>s->peak_payload) s->peak_payload=mf_memory.live;
    if(mf_memory.live_charged>s->peak_charged) s->peak_charged=mf_memory.live_charged;
}
void mf_memory_stage(const char *name)
{
    unsigned i=0;
    for(;i<mf_stage_count;i++) if(!strcmp(mf_stages[i].name,name)) break;
    if(i==mf_stage_count) {
        if(i>=MF_PROFILE_STAGES) return;
        mf_stages[i].name=name; mf_stage_count++;
    }
    mf_current_stage=i; peak();
}
void mf_memory_observe(size_t request,size_t charge,int allocated)
{
    if(!mf_stage_count) mf_memory_stage("bootstrap");
    struct mf_stage_memory *s=&mf_stages[mf_current_stage];
    if(request>s->largest_request) s->largest_request=request;
    if(charge>s->largest_charge) s->largest_charge=charge;
    if(allocated) s->allocations++; else s->failures++;
    peak();
}
