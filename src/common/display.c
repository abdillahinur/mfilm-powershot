/* GPL-2.0-or-later. Pure display mapping; hardware operations live in the HAL. */
#include "display.h"
int mf_display_init(struct mf_display *d,int width,int height)
{
    if(width<1||height<1||width>1920||height>1080) return 0;
    d->width=width; d->height=height;
    if(width*480<=height*720) { d->w=width; d->h=width*480/720; }
    else { d->h=height; d->w=height*720/480; }
    if(d->w<1||d->h<1) return 0;
    d->x=(width-d->w)/2; d->y=(height-d->h)/2; return 1;
}
int mf_display_source_y(const struct mf_display *d,int y)
{ return y<d->y||y>=d->y+d->h ? -1:(y-d->y)*480/d->h; }
int mf_display_source_x(const struct mf_display *d,int x)
{ return x<d->x||x>=d->x+d->w ? -1:(x-d->x)*720/d->w; }
uint32_t mf_display_vuya(uint32_t yuv,int opaque)
{ return (yuv&0xffffffu)|(opaque?0x03000000u:0); }
