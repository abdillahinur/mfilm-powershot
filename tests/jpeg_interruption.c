/* Exercise the production encoder's real output boundary with a controlled writer. */
#include "fos_jpeg.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int short_write;
const char *fos_port_model(void) { return "Synthetic fixture"; }
void *fos_port_alloc(int n) { return malloc(n); }
void fos_port_free(void *p) { free(p); }
void *fos_port_open(const char *path, int write) { return fopen(path, write ? "wb" : "rb"); }
int fos_port_remove(const char *path) { return remove(path); }
int fos_port_write(void *f, const void *p, int n)
{
    return (int)fwrite(p, 1, short_write && n > 0 ? n - 1 : n, f);
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    unsigned char rgb[32*16*3];
    memset(rgb, !strcmp(argv[1], "old") ? 30 : 180, sizeof(rgb));
    struct fos_jpeg *j = fos_jpeg_begin("frame.JPG", 32, 32, 92, NULL);
    if (!j) return 2;
    fos_jpeg_rows(j, rgb, 32*3, 16);
    if (!strcmp(argv[1], "crash")) _exit(9);
    if (strcmp(argv[1], "cancel")) fos_jpeg_rows(j, rgb, 32*3, 16);
    short_write = !strcmp(argv[1], "short");
    return fos_jpeg_end(j) ? 0 : 1;
}
