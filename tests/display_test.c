/* Display-map bounds and source pixel selection, independent of CHDK. GPL-2.0-or-later. */
#include "display.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    const int sizes[][2]={{360,240},{480,270},{720,480},{960,540},{1920,1080},{640,480}};
    for(unsigned i=0;i<sizeof(sizes)/sizeof(sizes[0]);i++) {
        struct mf_display d; assert(mf_display_init(&d,sizes[i][0],sizes[i][1]));
        assert(d.x>=0&&d.y>=0&&d.x+d.w<=d.width&&d.y+d.h<=d.height);
        assert(d.w*480-d.h*720<720&&d.h*720-d.w*480<720);
        for(int y=0;y<d.height;y++) { int s=mf_display_source_y(&d,y); assert(s==-1||(s>=0&&s<480)); }
        for(int x=0;x<d.width;x++) { int s=mf_display_source_x(&d,x); assert(s==-1||(s>=0&&s<720)); }
        assert(mf_display_source_x(&d,d.x)==0&&mf_display_source_y(&d,d.y)==0);
    }
    struct mf_display d;assert(!mf_display_init(&d,0,240));assert(!mf_display_init(&d,360,0));
    assert(mf_display_vuya(0x007f80fe,1)==0x037f80fe);
    puts("display: bounded mapping and exact VUYA byte packing passed");
}
