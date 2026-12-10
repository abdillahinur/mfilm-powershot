/* Local JSON telemetry writer. GPL-2.0-or-later. */
#include "runtime.h"
#include "mf_profile.h"
#include <stdio.h>
#include <stdlib.h>
void mf_profile_save(const char *path)
{
    if(!path||!*path) return;
    FILE *f=fopen(path,"wb");
    if(!f) { perror(path); exit(4); }
    size_t requested=0;
    for(unsigned i=0;i<mf_stage_count;i++) if(mf_stages[i].largest_request>requested) requested=mf_stages[i].largest_request;
    fprintf(f,"{\n  \"scope\": \"host allocation telemetry; camera peaks and allocator overhead unverified\",\n"
        "  \"limit_bytes\": %zu, \"block_limit_bytes\": %zu,\n  \"peak_payload_bytes\": %zu, \"peak_charged_bytes\": %zu,\n"
        "  \"largest_payload_bytes\": %zu, \"largest_charge_bytes\": %zu, \"largest_requested_payload_bytes\": %zu,\n  \"live_payload_bytes\": %zu, \"live_charged_bytes\": %zu,\n"
        "  \"allocation_header_bytes\": %zu, \"failures\": %u,\n  \"stages\": [\n",
        mf_memory.limit,mf_memory.block_limit,mf_memory.peak,mf_memory.peak_charged,mf_memory.largest,mf_memory.largest_charged,requested,
        mf_memory.live,mf_memory.live_charged,mf_allocation_charge(0),mf_memory.failures);
    for(unsigned i=0;i<mf_stage_count;i++) {
        const struct mf_stage_memory *s=&mf_stages[i];
        fprintf(f,"    {\"name\":\"%s\",\"peak_payload\":%zu,\"peak_charged\":%zu,\"largest_request\":%zu,\"largest_charge\":%zu,\"allocations\":%u,\"failures\":%u}%s\n",
                s->name,s->peak_payload,s->peak_charged,s->largest_request,s->largest_charge,s->allocations,s->failures,i+1==mf_stage_count?"":",");
    }
    fprintf(f,"  ]\n}\n");
    if(fclose(f)) { perror(path); exit(4); }
}
