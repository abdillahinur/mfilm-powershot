/* Minimal CHDK DNG ingress, separate from artistic processing. GPL-2.0-or-later. */
#ifndef MF_DNG_H
#define MF_DNG_H
#include <stdint.h>
typedef int (*mf_dng_read_at)(void *ctx,uint32_t offset,void *out,int size);
struct mf_dng {
    int width,height,bits,big_endian,orientation;
    int crop_l,crop_t,crop_w,crop_h,rphase;
    int black16,white,wb[3],fix_zero;
    float xyz[3][3];
    uint32_t offset,bytes,row_bytes;
    const char *error;
};
/* Strict single-strip, uncompressed CFA DNG. No allocation or default calibration. */
int mf_dng_parse(struct mf_dng *d,mf_dng_read_at read,void *ctx);
/* Packed bits are MSB-first for <16 bits; 16-bit words obey TIFF endianness. */
int mf_dng_unpack(const struct mf_dng *d,const uint8_t *packed,int size,uint16_t *samples,int count);
int mf_dng_fix_zero(const struct mf_dng *d, mf_dng_read_at read, void *ctx,
                    unsigned index, uint16_t *sample);
#endif
