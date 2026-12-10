/* CHDK r5560 C-library bridge, GPL-2.0-or-later. No firmware-address bindings. */
#ifndef MF_CHDK_COMPAT_H
#define MF_CHDK_COMPAT_H
#include <stddef.h>
#include <stdint.h>
#include "stdlib.h"
#ifndef offsetof
#define offsetof(type,member) __builtin_offsetof(type,member)
#endif
int snprintf_(char *out,size_t count,const char *format,...);
#define snprintf snprintf_
void *memmove(void *dest,const void *src,size_t n);
/* These are linked from the pinned compiler's libm, not Canon firmware. */
float expf(float); float exp2f(float); float logf(float); float log2f(float); float log10f(float);
float sinf(float); float cosf(float); float asinf(float); float sqrtf(float); float powf(float,float);
float fabsf(float); float floorf(float); float ceilf(float);
#endif
