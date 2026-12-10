/* Logical 720x480 artwork -> runtime CHDK logical display. GPL-2.0-or-later. */
#ifndef MF_DISPLAY_H
#define MF_DISPLAY_H
#include <stdint.h>
struct mf_display { int width,height,x,y,w,h; };
int mf_display_init(struct mf_display *d,int width,int height);
int mf_display_source_y(const struct mf_display *d,int y);
int mf_display_source_x(const struct mf_display *d,int x);
/* CHDK palette type 3: bytes V, U, Y, A; A=3 is opaque. */
uint32_t mf_display_vuya(uint32_t yuv,int opaque);
#endif
