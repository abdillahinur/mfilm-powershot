/* Instrument the original developer; DNG and CR2 share the original finishing chain. GPL-2.0-or-later. */
#define main mf_original_main
#define fos_port_alloc mf_original_alloc
#define fos_port_free mf_original_free
#define sim_films mf_asset_films
#include "devtest.c"
#undef main
#undef fos_port_alloc
#undef fos_port_free
#undef sim_films
#include "runtime.h"
#include "mf_profile.h"
void sim_films(void);
void mf_asset_films(void) { sim_films(); }
void *fos_port_alloc(int n) { return mf_alloc(n); }
void fos_port_free(void *p) { mf_free(p); }
int main(int argc,char **argv)
{
    if(getenv("MF_MEMORY_LIMIT")) mf_memory.limit=(size_t)strtoull(getenv("MF_MEMORY_LIMIT"),NULL,10);
    if(getenv("MF_BLOCK_LIMIT")) mf_memory.block_limit=(size_t)strtoull(getenv("MF_BLOCK_LIMIT"),NULL,10);
    int rc=mf_original_main(argc,argv);
    fos_dev_release();
    mf_profile_save(getenv("MF_PROFILE_PATH"));
    fprintf(stderr,"memory: live=%zu peak=%zu largest=%zu limit=%zu allocations=%u failures=%u\n",
            mf_memory.live,mf_memory.peak,mf_memory.largest,mf_memory.limit,mf_memory.allocations,mf_memory.failures);
    return rc;
}
