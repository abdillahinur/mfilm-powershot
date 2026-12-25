/* GPL-2.0-or-later. One production darkroom worker, supervised by the host queue. */
#include "runtime.h"
#include "fos_dev.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

void sim_films(void);
void *fos_port_alloc(int bytes) { return mf_alloc(bytes); }
void fos_port_free(void *p) { mf_free(p); }
void fos_port_log(const char *message) { fprintf(stderr, "%s\n", message); }
int fos_port_dev_cap(void) { return 0; }
int fos_port_ms(void)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int)((unsigned)now.tv_sec * 1000 + (unsigned)now.tv_nsec / 1000000);
}

int main(int argc, char **argv)
{
    if (argc != 8 || !getenv("FOS_LUT_DIR")) return 2;
    int frame = atoi(argv[2]), size = atoi(argv[3]), stamp = atoi(argv[6]);
    long limit = atol(argv[7]);
    if (frame < 1 || frame > FOS_MAX_FRAMES || size < 0 || size > 2 ||
        limit <= 0 || limit > 1087704 || (stamp != 0 && stamp != 1)) return 2;
    mf_memory.limit = (size_t)limit;
    sim_films();
    int film = 0;
    while (film < fos_nfilms && strcmp(argv[1], fos_films[film].key)) film++;
    if (film == fos_nfilms) return 2;
    fos_dev_cache(getenv("FOS_LUT_DIR"));
    struct fos_dev *job = fos_dev_start("input.DNG", "print.BMP", film, frame, argv[4], argv[5]);
    if (!job) return 1;
    fos_dev_jpeg(job, "print.JPG");
    if (size) fos_dev_big(job, size, "print.ZOM");
    fos_dev_stamp(job, stamp);
    int progress, w, h;
    do { progress = fos_dev_step(job, 200); } while (progress >= 0 && progress < 1000);
    int made = fos_dev_made(job, &w, &h);
    int ok = progress == 1000 && made == size && !mf_memory.failures;
    if (!ok) fprintf(stderr, "development failed or requested size refused: %s\n",
                     fos_dev_error(job) ? fos_dev_error(job) : "see allocation profile");
    fos_dev_free(job);
    fos_dev_release();
    if (ok) printf("%d %d %zu\n", w, h, mf_memory.peak_charged);
    return !ok;
}
