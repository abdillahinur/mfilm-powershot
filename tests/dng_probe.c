/* Exercise ingress independent of the image pipeline under ASan/UBSan. GPL-2.0-or-later. */
#include "mf_dng.h"
#include <stdio.h>
#include <stdlib.h>
static int read_at(void *ctx,uint32_t at,void *p,int n)
{
    FILE *f=ctx; return fseek(f,(long)at,SEEK_SET)==0 && fread(p,1,(size_t)n,f)==(size_t)n;
}
int main(int argc,char **argv)
{
    if(argc<2) return 2;
    FILE *f=fopen(argv[1],"rb"); if(!f) return 2;
    struct mf_dng d;
    if(!mf_dng_parse(&d,read_at,f)) { fprintf(stderr,"%s\n",d.error); fclose(f); return 1; }
    printf("%d %d %d %d %d %d %d %d %d %d %d\n",d.width,d.height,d.bits,d.orientation,d.crop_l,d.crop_t,d.crop_w,d.crop_h,d.black16,d.white,d.reject_zero);
    if(argc>2) {
        FILE *out=fopen(argv[2],"wb"); if(!out) return 2;
        uint8_t *b=malloc(d.row_bytes); uint16_t *s=malloc((size_t)d.width*2);
        if(!b||!s) return 2;
        for(int y=0;y<d.height;y++) {
            if(!read_at(f,d.offset+(unsigned)y*d.row_bytes,b,(int)d.row_bytes)||!mf_dng_unpack(&d,b,(int)d.row_bytes,s,d.width)) return 1;
            if(fwrite(s,2,(size_t)d.width,out)!=(size_t)d.width) return 2;
        }
        free(b); free(s); fclose(out);
    }
    fclose(f); return 0;
}
