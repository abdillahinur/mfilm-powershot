/* Corruption/torn-slot and budget invariants. GPL-2.0-or-later. */
#include "runtime.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
const int fos_nfstops=40;

int main(void)
{
    struct mf_state a={0},b={0}; uint8_t x[MF_STATE_BYTES],y[MF_STATE_BYTES];
    a.generation=9; a.roll.exposures=36; a.roll.loaded=1; a.roll.number=12; a.roll.film=67;
    a.roll.shot=14; a.roll.nrecent=1; a.roll.recent[0].no=14;
    strcpy(a.roll.loaded_at,"2026-12-09 12:01"); strcpy(a.roll.recent[0].time,"12:02"); strcpy(a.roll.recent[0].fstop,"3.6");
    a.settings[FS_CANON_OFF]=-1; a.settings[FS_SCR_FLIP]=-1;
    mf_state_encode(&a,x);
    assert(mf_state_decode(&b,x,sizeof(x),68));
    assert(b.roll.shot==14 && b.roll.film==67 && !strcmp(b.roll.recent[0].time,"12:02"));
    a.generation++; a.roll.shot++; mf_state_encode(&a,y);
    assert(mf_state_choose(x,sizeof(x),y,sizeof(y),&b,68)==1 && b.roll.shot==15);
    /* Every possible interrupted write must preserve the older complete generation. */
    for(size_t n=0;n<sizeof(y);n++) assert(mf_state_choose(x,sizeof(x),y,n,&b,68)==0 && b.roll.shot==14);
    for(size_t i=0;i<sizeof(y);i++) {
        y[i]^=0x80; assert(!mf_state_decode(&b,y,sizeof(y),68));
        assert(mf_state_choose(x,sizeof(x),y,sizeof(y),&b,68)==0); y[i]^=0x80;
    }
    a.generation=0xffffffffu; mf_state_encode(&a,x); a.generation=0; mf_state_encode(&a,y);
    assert(mf_state_choose(x,sizeof(x),y,sizeof(y),&b,68)==1);
    a.roll.film=68; mf_state_encode(&a,y); assert(!mf_state_decode(&b,y,sizeof(y),68));
    a.roll.film=0; a.settings[FS_SCR_WARM]=7; mf_state_encode(&a,y); assert(!mf_state_decode(&b,y,sizeof(y),68));
    mf_memory.limit=mf_allocation_charge(60)+mf_allocation_charge(40); void *p=mf_alloc(60); assert(p);
    assert(!mf_alloc(41) && mf_memory.live==60 && mf_memory.failures==1);
    void *q=mf_alloc(40); assert(q && mf_memory.peak==100); mf_free(p); mf_free(q); mf_free(NULL);
    assert(mf_memory.live==0 && mf_memory.live_charged==0 && !mf_alloc(-1));
    mf_memory.block_limit=mf_allocation_charge(31); assert(!mf_alloc(32));
    p=mf_alloc(31); assert(p); mf_free(p);
    puts("state: 512 truncations, 512 corruptions, generation wrap, invalid bounds, memory admission passed");
}
