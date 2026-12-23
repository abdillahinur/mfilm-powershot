/* Drive the original lab's public frame lookup against a host card fixture. */
#include "fos.h"
#include "fos_dev.h"
#include <stdio.h>
#include <stdlib.h>

void *fos_port_alloc(int size) { return malloc(size); }
void fos_port_free(void *ptr) { free(ptr); }
void fos_port_log(const char *message) { fprintf(stderr, "%s\n", message); }

int main(void)
{
    struct fos_lab_frame frames[8];
    int count = fos_lab_frames(1, frames, 8);
    for (int i = 0; i < count; i++)
        printf("%s %d %d\n", frames[i].cr2, frames[i].missing, frames[i].jpeg);
    return 0;
}
