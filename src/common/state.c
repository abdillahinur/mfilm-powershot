/* Portable, endian-stable two-slot state encoding. GPL-2.0-or-later. */
#include "runtime.h"
#include <string.h>

static void put(uint8_t *p, uint32_t x) { for (int i=0;i<4;i++) p[i]=(uint8_t)(x>>(8*i)); }
static uint32_t get(const uint8_t *p) { return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24; }
uint32_t mf_crc32(const uint8_t *p, size_t n)
{
    uint32_t c=~0u;
    while (n--) { c^=*p++; for (int i=0;i<8;i++) c=(c>>1)^(0xedb88320u & (0u-(c&1))); }
    return ~c;
}

void mf_state_encode(const struct mf_state *s, uint8_t out[MF_STATE_BYTES])
{
    memset(out,0,MF_STATE_BYTES);
    memcpy(out,"MFP1",4); put(out+4,1); put(out+8,s->generation); put(out+12,FS_COUNT);
    unsigned n=16;
    for(int i=0;i<FS_COUNT;i++,n+=4) put(out+n,(uint32_t)s->settings[i]);
    const struct fos_roll *r=&s->roll;
    int fields[]={r->loaded,r->number,r->film,r->exposures,r->shot,r->need_wind,r->nrecent};
    for(int i=0;i<7;i++,n+=4) put(out+n,(uint32_t)fields[i]);
    memcpy(out+n,r->loaded_at,20); n+=20;
    for(int i=0;i<FOS_RECENT;i++) {
        put(out+n,(uint32_t)r->recent[i].no); n+=4;
        memcpy(out+n,r->recent[i].time,6); n+=6;
        memcpy(out+n,r->recent[i].fstop,6); n+=6;
    }
    put(out+MF_STATE_BYTES-4,mf_crc32(out,MF_STATE_BYTES-4));
}

int mf_state_decode(struct mf_state *s,const uint8_t *in,size_t size,int nfilms)
{
    if(size!=MF_STATE_BYTES || memcmp(in,"MFP1",4) || get(in+4)!=1 || get(in+12)!=FS_COUNT ||
       get(in+MF_STATE_BYTES-4)!=mf_crc32(in,MF_STATE_BYTES-4)) return 0;
    struct mf_state t; memset(&t,0,sizeof(t));
    t.generation=get(in+8); unsigned n=16;
    for(int i=0;i<FS_COUNT;i++,n+=4) t.settings[i]=(int32_t)get(in+n);
    struct fos_roll *r=&t.roll;
    int *fields[]={&r->loaded,&r->number,&r->film,&r->exposures,&r->shot,&r->need_wind,&r->nrecent};
    for(int i=0;i<7;i++,n+=4) *fields[i]=(int32_t)get(in+n);
    memcpy(r->loaded_at,in+n,20); n+=20;
    if(r->loaded_at[19]) return 0;
    for(int i=0;i<FOS_RECENT;i++) {
        r->recent[i].no=(int32_t)get(in+n); n+=4;
        memcpy(r->recent[i].time,in+n,6); n+=6;
        memcpy(r->recent[i].fstop,in+n,6); n+=6;
        if(r->recent[i].time[5] || r->recent[i].fstop[5] || r->recent[i].no<0 || r->recent[i].no>40) return 0;
    }
    if((r->loaded!=0 && r->loaded!=1)||r->number<0||r->number>999||r->film<0||r->film>=nfilms||
       (r->exposures!=12 && r->exposures!=24 && r->exposures!=36)||r->shot<0||r->shot>40||
       r->nrecent<0||r->nrecent>FOS_RECENT||(r->need_wind!=0 && r->need_wind!=1)) return 0;
    /* Values are not trusted merely because their CRC is good. */
    const int lo[FS_COUNT]={0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,-6,-6,-6,-1,-1,0,0,0,0,0,0,-1};
    const int hi[FS_COUNT]={1,1,1,1,2,40,40,2,1,1,1,1,255,2,1,6,6,6,3,1,3,1,2,1,0x7fffffff,1,1};
    for(int i=0;i<FS_COUNT;i++) if(t.settings[i]<lo[i]||t.settings[i]>hi[i]) return 0;
    if(t.settings[FS_FILM]>=nfilms || t.settings[FS_FSTOP]>=fos_nfstops || t.settings[FS_LENS_WIDE]>=fos_nfstops) return 0;
    *s=t; return 1;
}

int mf_state_choose(const uint8_t *a,size_t na,const uint8_t *b,size_t nb,struct mf_state *out,int nfilms)
{
    struct mf_state x,y;
    int va=mf_state_decode(&x,a,na,nfilms), vb=mf_state_decode(&y,b,nb,nfilms);
    if(!va && !vb) return -1;
    if(va && (!vb || (int32_t)(x.generation-y.generation)>0)) { *out=x; return 0; }
    *out=y; return 1;
}
