/* GPL-2.0-or-later. Standard operations absent from CHDK's module export table. */
#include "compat.h"
void *memmove(void *dest,const void *src,size_t n)
{
    unsigned char *d=dest; const unsigned char *s=src;
    if((uintptr_t)d<(uintptr_t)s) for(size_t i=0;i<n;i++) d[i]=s[i];
    else while(n) { n--; d[n]=s[n]; }
    return dest;
}
/* newlib libm's error reporting needs no heap or FILE implementation. */
int *__errno(void) { static int value; return &value; }
void _putchar(char c) { (void)c; }
