/* Runs src/chdk/capture.c, the companion module's roll code, against the real
 * collector. msleep() plays spytask: the module waits, a receipt is written.
 * One process is one power cycle; "launch" is one module load. */
#include "compat.h"
#include <dirent.h>
#include <sys/stat.h>
#include "clock.h"
#include "capture.h"
#include "mf_collector.h"

static const struct fos_film films[] = {{.key = "cinestill800t", .iso = 800}, {.key = "portra400", .iso = 400}};
const struct fos_film *fos_films = films;
int fos_nfilms = 2;
const int fos_nfstops = 40;
static int set_opened;
static int asked_open(void) { int was = set_opened; set_opened = 0; return was; }
const struct mf_capture_api mf_capture = {MF_CAPTURE_MAGIC, MF_CAPTURE_API, sizeof(mf_capture),
                                          mf_collector_arm, mf_collector_status, asked_open};
static struct mf_state state;
static int ticks, fail_save, no_memory, stuck, iso;

int get_tick_count(void) { return ticks; }
static void format(char out[MF_LOADED_BYTES], uint32_t when)
{
    time_t t = (time_t)when;
    memset(out, 0, MF_LOADED_BYTES);
    strftime(out, MF_LOADED_BYTES, "%Y-%m-%d %H:%M:%S", gmtime(&t));
}
void msleep(long ms)
{
    ticks += (int)ms;
    if (!stuck) mf_collector_service((uint32_t)ticks, format);
}
struct tm *module_localtime(void)
{
    time_t t = 1796833315 + ticks / 1000;
    return gmtime(&t);
}
void shooting_set_iso_mode(int v) { iso = v; }
void get_target_dir_name(char *out) { strcpy(out, "A/DCIM/101___12"); }
void *fos_port_alloc(int n) { return no_memory ? 0 : malloc((size_t)n); }
void fos_port_free(void *p) { free(p); }
void fos_port_log(const char *text) { printf("log: %s\n", text); }
int fos_port_list(const char *path, int (*fn)(void *, const char *, int), void *ctx)
{
    DIR *dir = opendir(path);
    struct dirent *e;
    int n = 0;
    if (!dir) return -1;
    while ((e = readdir(dir))) {
        char full[600];
        struct stat st;
        snprintf(full, sizeof(full), "%s/%s", path, e->d_name);
        if (e->d_name[0] == '.' || stat(full, &st)) continue;
        n++;
        if (!fn(ctx, e->d_name, S_ISDIR(st.st_mode))) break;
    }
    closedir(dir);
    return n;
}

static int save(void)
{
    uint8_t bytes[MF_STATE_BYTES];
    if (fail_save) return 0;
    state.generation++;
    mf_state_encode(&state, bytes);
    FILE *f = fopen("state", "wb");
    return f && fwrite(bytes, 1, sizeof(bytes), f) == sizeof(bytes) && !fclose(f);
}

int main(void)
{
    char command[16];
    int a, b;
    mf_collector_boot("A/");
    while (scanf("%15s %d %d", command, &a, &b) == 3) {
        int result = 1;
        if (!strcmp(command, "launch")) {
            uint8_t bytes[MF_STATE_BYTES + 1];
            FILE *f = fopen("state", "rb");
            size_t n = f ? fread(bytes, 1, sizeof(bytes), f) : 0;
            if (f) fclose(f);
            memset(&state, 0, sizeof(state));
            state.roll.exposures = 36;
            state.settings[FS_HUD] = state.settings[FS_WIND] = 1;
            if (n && !mf_state_decode(&state, bytes, n, fos_nfilms)) return 3;
            if (mf_capture_resume(&state)) result = save();
        }
        else if (!strcmp(command, "opened")) set_opened = a;
        else if (!strcmp(command, "setting")) { state.settings[a] = b; mf_capture_settings(&state); result = save(); }
        else if (!strcmp(command, "reapply")) { iso = 0; mf_capture_reapply(&state); }
        else if (!strcmp(command, "load")) result = mf_capture_load(&state, a, b, save);
        else if (!strcmp(command, "rewind")) result = mf_capture_rewind(&state, save);
        else if (!strcmp(command, "shoot")) {
            for (int i = a; i <= b; i++) {
                char dng[64], jpeg[64];
                struct mf_exposure e = {.raw = MF_RAW_SAVED, .raw_bytes = 1000, .file_number = i, .fnumber100 = 351,
                                        .tick = (uint32_t)ticks, .time = (uint32_t)(1796833315 + i), .dng = dng, .jpeg = jpeg};
                snprintf(dng, sizeof(dng), "A/DCIM/101___12/CRW_%04d.DNG", i);
                snprintf(jpeg, sizeof(jpeg), "A/DCIM/101___12/IMG_%04d.JPG", i);
                mf_collector_note(&e);
                if (i < b) msleep(20);      /* the last one is still pending */
            }
        }
        else if (!strcmp(command, "set")) { fail_save = a & 1; no_memory = a & 2; stuck = a & 4; }
        else return 2;
        struct mf_capture_status s;
        struct mf_capture_view v;
        mf_collector_status(&s);
        mf_collector_view(&v);
        printf("%s result=%d loaded=%d number=%d film=%d exposures=%d shot=%d recent=%d ended=%d armed=%d roll=%d pending=%d iso=%d options=%d opening=%d\n",
               command, result, state.roll.loaded, state.roll.number, state.roll.film, state.roll.exposures,
               state.roll.shot, state.roll.recent[0].no, mf_capture_roll_ended, s.armed, s.roll, s.pending, iso, v.options, mf_capture_opening);
    }
    return 0;
}
