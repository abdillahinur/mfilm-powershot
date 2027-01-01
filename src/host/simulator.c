/* Host adapter for the original M-Film simulator, 2026-12-09.
 * Reuses upstream screens/animation/event timing. GPL-2.0-or-later.
 */
#define main mf_upstream_main
#define fos_port_alloc mf_original_alloc
#define fos_port_free mf_original_free
#define fos_port_action mf_original_action
#define fos_port_set mf_original_set
#include "sim.c"
#undef main
#undef fos_port_alloc
#undef fos_port_free
#undef fos_port_action
#undef fos_port_set
#include "runtime.h"
#include "mf_profile.h"
#include "hold.h"
#include <unistd.h>

static const char *state_dir;
static uint32_t generation;

void *fos_port_alloc(int n) { return mf_alloc(n); }
void fos_port_free(void *p) { mf_free(p); }

/* MF_VITALS: "ms:battery,heat,card_kb;..." stands in for the camera's sensors. */
int fos_port_hold(int between)
{
    static int current;
    const char *p = getenv("MF_VITALS");
    struct mf_vitals v = {.battery = -1};
    for (; p && *p; p = strchr(p, ';') ? strchr(p, ';') + 1 : "") {
        int ms, battery, heat; unsigned card;
        if (sscanf(p, "%d:%d,%d,%u", &ms, &battery, &heat, &card) != 4 || ms > now_ms) break;
        v = (struct mf_vitals){.battery = battery, .card_kb = card, .card_known = 1};
        mf_vitals_heat(&v, heat);
    }
    return current = mf_hold(current, &v, between);
}

static void save_state(void)
{
    if(!state_dir) return;
    struct mf_state s; uint8_t bytes[MF_STATE_BYTES]; char path[512];
    s.generation=++generation; s.roll=roll; memcpy(s.settings,settings,sizeof(settings));
    mf_state_encode(&s,bytes);
    snprintf(path,sizeof(path),"%s/STATE%d.DAT",state_dir,(int)(generation&1));
    FILE *f=fopen(path,"wb");
    if(!f || fwrite(bytes,1,sizeof(bytes),f)!=sizeof(bytes) || fflush(f) || fsync(fileno(f))) {
        fprintf(stderr,"state write failed: %s\n",path); if(f) fclose(f); exit(3);
    }
    if(fclose(f)) { perror(path); exit(3); }
}

void fos_port_set(int s,int v) { mf_original_set(s,v); save_state(); }

void fos_port_action(int a,int x,int y)
{
    if(a==FA_LOAD && (x<0 || x>=fos_nfilms || y<0 || y>=FOS_NEXP || roll.number>=999)) {
        fos_port_log("load rejected: film, exposure choice, or roll number out of bounds"); return;
    }
    mf_original_action(a,x,y);
    if(a==FA_LOAD || a==FA_REWIND) save_state();
}

int main(int argc,char **argv)
{
    if(getenv("MF_MEMORY_LIMIT")) mf_memory.limit=(size_t)strtoull(getenv("MF_MEMORY_LIMIT"),NULL,10);
    if(getenv("MF_BLOCK_LIMIT")) mf_memory.block_limit=(size_t)strtoull(getenv("MF_BLOCK_LIMIT"),NULL,10);
    state_dir=getenv("MF_STATE");
    if(state_dir) {
        char path[512]; uint8_t bytes[2][MF_STATE_BYTES+1]; size_t ns[2]={0,0}; int exists=0;
        for(int i=0;i<2;i++) {
            snprintf(path,sizeof(path),"%s/STATE%d.DAT",state_dir,i);
            FILE *f=fopen(path,"rb"); if(!f) continue;
            exists=1; ns[i]=fread(bytes[i],1,sizeof(bytes[i]),f); fclose(f);
        }
        /* Profiles load before state validation, so every shelf film is valid. */
        sim_films();
        struct mf_state s;
        if(mf_state_choose(bytes[0],ns[0],bytes[1],ns[1],&s,fos_nfilms)>=0) {
            generation=s.generation; roll=s.roll; memcpy(settings,s.settings,sizeof(settings));
        } else if(exists) { fprintf(stderr,"both persistence slots invalid; refusing to reset roll\n"); return 3; }
        else { memset(&roll,0,sizeof(roll)); roll.exposures=36; }
    }
    int rc=mf_upstream_main(argc,argv);
#ifdef MF_LIVE_HOST
    extern void mf_live_viewfinder(void);
    if (!rc && !getenv("M5_CAPTURE_MS")) mf_live_viewfinder();
#endif
    if(!rc) save_state();
    mf_profile_save(getenv("MF_PROFILE_PATH"));
    fprintf(stderr,"memory: live=%zu peak=%zu largest=%zu limit=%zu allocations=%u failures=%u\n",
            mf_memory.live,mf_memory.peak,mf_memory.largest,mf_memory.limit,mf_memory.allocations,mf_memory.failures);
    return rc;
}
