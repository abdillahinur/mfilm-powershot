/* Original binary font/profile formats, accounted and loaded once. GPL-2.0-or-later. */
#include "runtime.h"
#include <stdio.h>
#include <stdlib.h>

static uint8_t *font_blob,*film_blob;
static uint8_t *load(const char *path,int *n)
{
    FILE *f=fopen(path,"rb"); if(!f) return NULL;
    if(fseek(f,0,SEEK_END)) { fclose(f); return NULL; }
    long size=ftell(f);
    if(size<=0 || size>1024*1024 || fseek(f,0,SEEK_SET)) { fclose(f); return NULL; }
    uint8_t *b=mf_alloc((int)size);
    if(!b || fread(b,1,(size_t)size,f)!=(size_t)size) { mf_free(b); fclose(f); return NULL; }
    fclose(f); *n=(int)size; return b;
}
void sim_fonts(void)
{
    if(font_blob) return;
    const char *p=getenv("FOS_FONT"); if(!p) p="out/" FOS_FONT_FILE;
    int n=0; font_blob=load(p,&n);
    if(!font_blob || !fos_fonts_load(font_blob,n)) { fprintf(stderr,"%s: missing, invalid, or exceeds memory budget\n",p); exit(1); }
}
void sim_films(void)
{
    if(film_blob) return;
    const char *p=getenv("FOS_FILMS"); if(!p) p="out/" FOS_FILM_FILE;
    int n=0; film_blob=load(p,&n);
    if(!film_blob || !fos_films_load(film_blob,n)) { fprintf(stderr,"%s: missing, invalid, or exceeds memory budget\n",p); exit(1); }
}
