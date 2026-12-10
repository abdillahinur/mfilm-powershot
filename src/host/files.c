/* Filesystem policy around the upstream POSIX backend. GPL-2.0-or-later.
 * Reference binaries remain unrestricted, and only operate on test fixtures.
 */
#define fos_port_open mf_original_open
#define fos_port_remove mf_original_remove
#define fos_port_mkdir mf_original_mkdir
#include "port_files.c"
#undef fos_port_open
#undef fos_port_remove
#undef fos_port_mkdir
#include <strings.h>
#include <limits.h>
#include <unistd.h>

static int raw_name(const char *p)
{
    const char *e=strrchr(p,'.');
    return e && (!strcasecmp(e,".CR2") || !strcasecmp(e,".DNG") || !strcasecmp(e,".CRW") || !strcasecmp(e,".RAW"));
}
static int within_card(const char *p)
{
    char root[PATH_MAX], real[PATH_MAX], parent[PATH_MAX];
    if(!realpath(fos_port_card(),root)) return 0;
    if(!realpath(p,real)) {
        if(strlen(p)>=sizeof(parent)) return 0;
        strcpy(parent,p); char *s=strrchr(parent,'/');
        if(!s) return 0; *s=0;
        if(!realpath(parent,real)) return 0;
    }
    size_t n=strlen(root);
    return !strncmp(real,root,n) && (real[n]==0 || real[n]=='/');
}
void *fos_port_open(const char *p,int write)
{
    if((write && raw_name(p)) || !within_card(p)) { fprintf(stderr,"protected access: %s\n",p); return NULL; }
    return mf_original_open(p,write);
}
int fos_port_remove(const char *p)
{
    if(raw_name(p) || !within_card(p)) { fprintf(stderr,"protected remove: %s\n",p); return -1; }
    return mf_original_remove(p);
}
int fos_port_mkdir(const char *p)
{
    if(!within_card(p)) { fprintf(stderr,"protected mkdir: %s\n",p); return -1; }
    return mf_original_mkdir(p);
}
