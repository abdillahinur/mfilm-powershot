/* DNG adapter added 2026-12-09, GPL-2.0-or-later.
 * Scope derived from CHDK r5560 modules/dng.c IFD0/IFD1. Unsupported variants fail closed.
 */
#include "mf_dng.h"
#include <string.h>

#define MF_FILE_MAX 0x7fffffffu
struct parser { struct mf_dng *d; mf_dng_read_at read; void *ctx; };
struct tag { uint32_t count,value,at; int type; };
static uint32_t u16(const uint8_t *b,int be) { return be?((uint32_t)b[0]<<8|b[1]):((uint32_t)b[1]<<8|b[0]); }
static uint32_t u32(const uint8_t *b,int be) { return be?(u16(b,1)<<16|u16(b+2,1)):(u16(b+2,0)<<16|u16(b,0)); }
static int bad(struct parser *p,const char *s) { p->d->error=s; return 0; }
static int rd(struct parser *p,uint32_t at,void *b,int n)
{
    if(n<0 || at>MF_FILE_MAX || (uint32_t)n>MF_FILE_MAX-at) return bad(p,"DNG offset overflow");
    if(!p->read(p->ctx,at,b,n)) return bad(p,"truncated DNG");
    return 1;
}
static int bytes_type(int t)
{
    switch(t) { case 1:case 2:case 7:return 1; case 3:return 2; case 4:case 9:return 4; case 5:case 10:return 8; default:return 0; }
}
/* 1 found, 0 absent, -1 malformed. Duplicate tags fail; count/offset arithmetic is bounded. */
static int tag(struct parser *p,uint32_t ifd,int id,struct tag *t)
{
    uint8_t b[12],n2[2]; int found=0,be=p->d->big_endian;
    memset(t,0,sizeof(*t));
    if(!rd(p,ifd,n2,2)) return -1;
    unsigned n=u16(n2,be);
    if(n>256 || ifd>MF_FILE_MAX-2-12*n-4) { bad(p,"invalid DNG directory"); return -1; }
    for(unsigned i=0;i<n;i++) {
        if(!rd(p,ifd+2+12*i,b,12)) return -1;
        if((int)u16(b,be)!=id) continue;
        if(found) { bad(p,"duplicate DNG tag"); return -1; }
        found=1; t->type=(int)u16(b+2,be); t->count=u32(b+4,be); t->value=u32(b+8,be);
        int sz=bytes_type(t->type);
        if(!sz || !t->count || t->count>4096 || t->count>MF_FILE_MAX/(unsigned)sz) { bad(p,"invalid DNG tag"); return -1; }
        t->at=t->count*(unsigned)sz<=4 ? ifd+2+12*i+8:t->value;
    }
    return found;
}
static int integer(struct parser *p,const struct tag *t,unsigned i,uint32_t *v)
{
    uint8_t b[4]; int sz=bytes_type(t->type);
    if(i>=t->count || (t->type!=1 && t->type!=3 && t->type!=4)) return bad(p,"unsupported DNG integer type");
    if(!rd(p,t->at+i*(unsigned)sz,b,sz)) return 0;
    *v=sz==1?b[0]:sz==2?u16(b,p->d->big_endian):u32(b,p->d->big_endian); return 1;
}
static int number(struct parser *p,const struct tag *t,unsigned i,float *v)
{
    if(t->type==5 || t->type==10) {
        uint8_t b[8]; if(i>=t->count || !rd(p,t->at+8*i,b,8)) return 0;
        uint32_t x=u32(b,p->d->big_endian),y=u32(b+4,p->d->big_endian);
        if(!y || (t->type==10 && (int32_t)y<=0)) return bad(p,"invalid DNG rational");
        *v=t->type==10?(float)(int32_t)x/(float)(int32_t)y:(float)x/(float)y;
        if(*v!=*v || *v>1e8f || *v< -1e8f) return bad(p,"invalid DNG numeric value");
        return 1;
    }
    uint32_t x; if(!integer(p,t,i,&x)) return 0; *v=(float)x; return 1;
}
static int scalar(struct parser *p,uint32_t ifd,int id,uint32_t *v)
{
    struct tag t; int r=tag(p,ifd,id,&t);
    if(r!=1 || t.count!=1) return bad(p,"required DNG scalar missing");
    return integer(p,&t,0,v);
}
static int inherited(struct parser *p,uint32_t raw,uint32_t root,int id,struct tag *t)
{
    int r=tag(p,raw,id,t);
    if(r==0 && raw!=root) r=tag(p,root,id,t);
    return r;
}
int mf_dng_parse(struct mf_dng *d,mf_dng_read_at read,void *ctx)
{
    memset(d,0,sizeof(*d)); struct parser p={d,read,ctx}; uint8_t h[8];
    if(!rd(&p,0,h,8)) return 0;
    if(!((h[0]=='I' && h[1]=='I') || (h[0]=='M' && h[1]=='M'))) return bad(&p,"not a TIFF/DNG file");
    d->big_endian=h[0]=='M'; int be=d->big_endian;
    if(u16(h+2,be)!=42) return bad(&p,"unsupported TIFF magic");
    uint32_t root=u32(h+4,be),raw=0,queue[16],seen[16]; int nq=1,ns=0;
    queue[0]=root;
    struct tag t;
    if(tag(&p,root,0xc612,&t)!=1 || t.type!=1 || t.count!=4) return bad(&p,"not a DNG file");
    uint32_t major; if(!integer(&p,&t,0,&major)||major!=1) return bad(&p,"unsupported DNG version");
    /* CHDK puts the raw in a SubIFD. Bound traversal and reject cycles. */
    for(int i=0;i<nq;i++) {
        uint32_t at=queue[i],photo=0;
        for(int j=0;j<ns;j++) if(seen[j]==at) return bad(&p,"cyclic DNG directory");
        seen[ns++]=at;
        int r=tag(&p,at,0x106,&t);
        if(r<0) return 0;
        if(r==1 && (!integer(&p,&t,0,&photo) || t.count!=1)) return bad(&p,"invalid DNG photometric tag");
        if(photo==0x8023) { if(raw) return bad(&p,"multiple CFA images unsupported"); raw=at; }
        r=tag(&p,at,0x14a,&t); if(r<0) return 0;
        if(r==1) for(unsigned k=0;k<t.count;k++) {
            uint32_t sub; if(nq>=16 || !integer(&p,&t,k,&sub) || !sub) return bad(&p,"too many DNG directories");
            queue[nq++]=sub;
        }
        uint8_t nb[2],next[4]; if(!rd(&p,at,nb,2)||!rd(&p,at+2+12*u16(nb,be),next,4)) return 0;
        uint32_t nx=u32(next,be);
        if(nx) { if(nq>=16) return bad(&p,"too many DNG directories"); queue[nq++]=nx; }
    }
    if(!raw) return bad(&p,"no CFA raw in DNG");
    uint32_t w,hg,bits,compression,spp,rows,off,len;
    if(!scalar(&p,raw,0x100,&w)||!scalar(&p,raw,0x101,&hg)||!scalar(&p,raw,0x102,&bits)||
       !scalar(&p,raw,0x103,&compression)||!scalar(&p,raw,0x115,&spp)||!scalar(&p,raw,0x116,&rows)||
       !scalar(&p,raw,0x111,&off)||!scalar(&p,raw,0x117,&len)) return 0;
    if(w<64 || hg<64 || w>9000 || hg>9000 || w*hg>60000000u || (w&1) ||
       (bits!=12 && bits!=16) || compression!=1 || spp!=1 || rows<hg)
        return bad(&p,"unsupported DNG layout (need 12/16-bit single-strip uncompressed CFA)");
    d->width=(int)w; d->height=(int)hg; d->bits=(int)bits; d->row_bytes=(w*bits+7)/8;
    if(len!=d->row_bytes*hg || off>MF_FILE_MAX-len) return bad(&p,"invalid DNG strip length");
    d->offset=off; d->bytes=len;
    uint8_t last; if(!rd(&p,off+len-1,&last,1)) return 0;
    int r=tag(&p,raw,0x10a,&t); if(r<0) return 0;
    if(r==1) { uint32_t fill; if(!integer(&p,&t,0,&fill)||fill!=1) return bad(&p,"unsupported DNG fill order"); }
    uint32_t cfa[4],dim[2];
    if(tag(&p,raw,0x828d,&t)!=1||t.count!=2||!integer(&p,&t,0,&dim[0])||!integer(&p,&t,1,&dim[1])||dim[0]!=2||dim[1]!=2)
        return bad(&p,"unsupported DNG CFA dimensions");
    if(tag(&p,raw,0x828e,&t)!=1||t.type!=1||t.count!=4) return bad(&p,"missing DNG CFA pattern");
    for(int i=0;i<4;i++) if(!integer(&p,&t,(unsigned)i,&cfa[i])) return 0;
    if(cfa[0]==0&&cfa[1]==1&&cfa[2]==1&&cfa[3]==2) d->rphase=0;
    else if(cfa[0]==1&&cfa[1]==2&&cfa[2]==0&&cfa[3]==1) d->rphase=1;
    else return bad(&p,"unsupported DNG CFA phase");
    uint32_t active[4]={0,0,hg,w};
    r=tag(&p,raw,0xc68d,&t); if(r<0) return 0;
    if(r==1) {
        if(t.count!=4) return bad(&p,"invalid DNG active area");
        for(int i=0;i<4;i++) if(!integer(&p,&t,(unsigned)i,&active[i])) return 0;
    }
    if(active[0]>=active[2]||active[1]>=active[3]||active[2]>hg||active[3]>w) return bad(&p,"DNG active area outside sensor");
    uint32_t origin[2]={0,0},crop[2]={active[3]-active[1],active[2]-active[0]};
    r=tag(&p,raw,0xc61f,&t); if(r<0) return 0;
    if(r==1 && (t.count!=2||!integer(&p,&t,0,&origin[0])||!integer(&p,&t,1,&origin[1]))) return bad(&p,"unsupported DNG crop origin");
    r=tag(&p,raw,0xc620,&t); if(r<0) return 0;
    if(r==1 && (t.count!=2||!integer(&p,&t,0,&crop[0])||!integer(&p,&t,1,&crop[1]))) return bad(&p,"unsupported DNG crop size");
    if(crop[0]<64||crop[1]<64||origin[0]>active[3]-active[1]||origin[1]>active[2]-active[0]||
       crop[0]>active[3]-active[1]-origin[0]||crop[1]>active[2]-active[0]-origin[1]) return bad(&p,"DNG crop outside active area");
    d->crop_l=(int)(active[1]+origin[0]); d->crop_t=(int)(active[0]+origin[1]); d->crop_w=(int)crop[0]; d->crop_h=(int)crop[1];
    d->orientation=1; r=inherited(&p,raw,root,0x112,&t); if(r<0) return 0;
    if(r==1) { uint32_t o; if(!integer(&p,&t,0,&o)||(o!=1&&o!=3&&o!=6&&o!=8)) return bad(&p,"unsupported DNG orientation"); d->orientation=(int)o; }
    float black,white;
    if(inherited(&p,raw,root,0xc61a,&t)!=1||t.count!=1||!number(&p,&t,0,&black)) return bad(&p,"missing/scaled DNG black level unsupported");
    if(inherited(&p,raw,root,0xc61d,&t)!=1||t.count!=1||!number(&p,&t,0,&white)||black<0||white<=black+1||white>(float)((1u<<bits)-1))
        return bad(&p,"invalid DNG black/white levels");
    d->black16=(int)(black*16+0.5f); d->white=(int)(white+0.5f);
    if(inherited(&p,raw,root,0xc621,&t)!=1||t.type!=10||t.count!=9) return bad(&p,"missing DNG color matrix");
    for(int i=0;i<9;i++) if(!number(&p,&t,(unsigned)i,&d->xyz[i/3][i%3])||d->xyz[i/3][i%3]>8||d->xyz[i/3][i%3]<-8) return bad(&p,"invalid DNG color matrix");
    /* Matrix must be invertible and have meaningful positive row sums. */
    float (*m)[3]=d->xyz;
    float det=m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])-m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])+m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]);
    if(det>-0.000001f&&det<0.000001f) return bad(&p,"singular DNG color matrix");
    for(int i=0;i<3;i++) if(m[i][0]+m[i][1]+m[i][2]<0.001f) return bad(&p,"invalid DNG matrix white");
    /* CHDK emits matrix1 at D65, identity calibration and unit AnalogBalance.
       Other illuminants/calibration require a colorimetric adaptation, not a guessed result. */
    if(inherited(&p,raw,root,0xc65a,&t)!=1) return bad(&p,"missing DNG calibration illuminant");
    uint32_t illum; if(!integer(&p,&t,0,&illum)||illum!=21) return bad(&p,"DNG matrix is not D65");
    const int matrix_tags[]={0xc623,0xc624};
    for(int k=0;k<2;k++) {
        r=inherited(&p,raw,root,matrix_tags[k],&t); if(r<0) return 0;
        if(r==1) {
            if(t.count!=9) return bad(&p,"invalid DNG calibration");
            for(int i=0;i<9;i++) { float v; if(!number(&p,&t,(unsigned)i,&v)||v!=(i%4==0?1.0f:0.0f)) return bad(&p,"nonidentity DNG calibration unsupported"); }
        }
    }
    r=inherited(&p,raw,root,0xc627,&t); if(r<0) return 0;
    if(r==1) for(int i=0;i<3;i++) { float v; if(t.count!=3||!number(&p,&t,(unsigned)i,&v)||v!=1.0f) return bad(&p,"nonunit DNG analog balance unsupported"); }
    float neutral[3];
    if(inherited(&p,raw,root,0xc628,&t)!=1||t.count!=3) return bad(&p,"missing DNG shot neutral");
    for(int i=0;i<3;i++) if(!number(&p,&t,(unsigned)i,&neutral[i])||neutral[i]<=0) return bad(&p,"invalid DNG shot neutral");
    for(int i=0;i<3;i++) {
        float v=neutral[1]/neutral[i]; if(v<0.125f||v>8.0f) return bad(&p,"DNG white balance out of range");
        d->wb[i]=(int)(v*1024+0.5f);
    }
    const int op_tags[]={0xc740,0xc741,0xc742};
    for(int i=0;i<3;i++) {
        r=inherited(&p,raw,root,op_tags[i],&t); if(r<0) return 0;
        if(r==1) {
            uint8_t op[28];
            if(t.type!=7||t.count<4||!rd(&p,t.at,op,t.count<28?(int)t.count:28)) return bad(&p,"invalid DNG opcode list");
            if(u32(op,1)==0) continue;
            if(i!=0||t.count!=28||u32(op,1)!=1||u32(op+4,1)!=4||u32(op+8,1)!=0x01030000||
               u32(op+16,1)!=8||u32(op+20,1)!=0||u32(op+24,1)!=(d->rphase?2u:0u))
                return bad(&p,"unsupported DNG correction opcode");
            d->fix_zero=1;
        }
    }
    const int transform_tags[]={0xc618,0xc61b,0xc61c};
    for(int i=0;i<3;i++) {
        r=inherited(&p,raw,root,transform_tags[i],&t);
        if(r<0) return 0;
        if(r==1) return bad(&p,"DNG linearization/black delta unsupported");
    }
    d->error=0; return 1;
}

int mf_dng_unpack(const struct mf_dng *d,const uint8_t *p,int size,uint16_t *out,int n)
{
    if(n<0||n>9000||size<0||(uint32_t)size<(uint32_t)(n*d->bits+7)/8) return 0;
    if(d->bits==16) { for(int i=0;i<n;i++) out[i]=(uint16_t)u16(p+2*i,d->big_endian); return 1; }
    if(d->bits!=12 || (n&1)) return 0;
    for(int i=0;i<n;i+=2,p+=3) { out[i]=(uint16_t)((unsigned)p[0]<<4|p[1]>>4); out[i+1]=(uint16_t)((unsigned)(p[1]&15)<<8|p[2]); }
    return 1;
}

/* Pinned CHDK core/raw.c patch_bad_pixel averages the nonzero diagonal
 * neighbours two CFA sites away. Read the original strip for each tap so
 * correction is independent of chunk boundaries and traversal order. */
int mf_dng_fix_zero(const struct mf_dng *d, mf_dng_read_at read, void *ctx,
                    unsigned index, uint16_t *sample)
{
    int x = index % d->width, y = index / d->width;
    unsigned sum = 0, count = 0;
    for (int dy = -2; dy <= 2; dy += 4) {
        int ny = y + dy;
        if (ny < 0 || ny >= d->height) continue;
        for (int dx = -2; dx <= 2; dx += 4) {
            int nx = x + dx;
            if (nx < 0 || nx >= d->width) continue;
            uint32_t at = d->offset + (unsigned)ny * d->row_bytes
                        + (unsigned)(nx & ~1) * d->bits / 8;
            uint8_t packed[4];
            uint16_t pair[2];
            int size = d->bits / 4;
            if (!read(ctx, at, packed, size) ||
                !mf_dng_unpack(d, packed, size, pair, 2)) return 0;
            if (pair[nx & 1]) {
                sum += pair[nx & 1];
                count++;
            }
        }
    }
    if (!count) return 0;
    *sample = (uint16_t)(sum / count);
    return 1;
}
