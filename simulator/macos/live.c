/* GPL-2.0-or-later. Share the host simulator's indexed surface, palette,
 * state codec and filesystem policy. Only input, presentation and pacing differ. */
#define fos_port_key scripted_key
#define fos_port_sleep scripted_sleep
#define fos_port_abort scripted_abort
#include "../../src/host/simulator.c"
#undef fos_port_key
#undef fos_port_sleep
#undef fos_port_abort

void window_present(const unsigned char *rgb, int width, int height);
int window_key(void);
int window_closed(void);

static unsigned char rgb[FOS_W * FOS_H * 3];

static void expand_frame(void)
{
    for (size_t i = 0; i < sizeof(screen); ++i) {
        /* Upstream sim/topng.py uses dull green where LiveView shows through. */
        uint32_t color = screen[i] ? cur_pal[screen[i]] : 0x28463c;
        rgb[3*i] = color >> 16;
        rgb[3*i+1] = color >> 8;
        rgb[3*i+2] = color;
    }
}

int fos_port_key(void)
{
    return getenv("M5_CAPTURE_MS") ? scripted_key() : window_key();
}

int fos_port_abort(void)
{
    return getenv("M5_CAPTURE_MS") ? scripted_abort() : window_closed();
}

void fos_port_sleep(int ms)
{
    const char *capture = getenv("M5_CAPTURE_MS");
    if (capture) {
        int previous = frame_no;
        scripted_sleep(ms);
        if (frame_no != previous && last_dump >= atoi(capture)) {
            expand_frame();
            FILE *f = fopen("capture.rgb", "wb");
            if (!f || fwrite(rgb, 1, sizeof(rgb), f) != sizeof(rgb) || fclose(f)) {
                perror("capture.rgb"); exit(1);
            }
            printf("%d\n", last_dump);
            end_t = -1;
        }
        return;
    }
    if (frame_dirty) {
        expand_frame();
        window_present(rgb, FOS_W, FOS_H);
        frame_dirty = 0;
        ms += FRAME_MS;
    }
    usleep((useconds_t)ms * 1000);
    now_ms += ms;
}

#include <spawn.h>
#include <sys/wait.h>
#include <errno.h>
#include "fos_dev.h"
extern char **environ;

static int expose(void)
{
    if (!roll.loaded || roll.shot >= roll.exposures || roll.need_wind) return 0;
    const char *python = getenv("MF_CAPTURE_PY"), *script = getenv("MF_CAPTURE_SCRIPT");
    if (!python || !script) return 0;
    char number[12], frame[12], count[12], aperture[12];
    snprintf(number, sizeof(number), "%d", roll.number);
    snprintf(frame, sizeof(frame), "%d", roll.shot + 1);
    snprintf(count, sizeof(count), "%d", roll.exposures);
    fos_format_fstop(aperture, sizeof(aperture), settings[FS_FSTOP]);
    char *args[] = {(char *)python, (char *)script, number, frame, count,
                    (char *)fos_films[roll.film].key, aperture, roll.loaded_at, NULL};
    pid_t child;
    if (posix_spawn(&child, python, NULL, NULL, args, environ)) return 0;
    int status;
    while (waitpid(child, &status, 0) < 0) if (errno != EINTR) return 0;
    if (!WIFEXITED(status) || WEXITSTATUS(status)) return 0;
    roll.shot++;
    roll.need_wind = settings[FS_WIND] && roll.shot < roll.exposures;
    if (roll.nrecent < FOS_RECENT) roll.nrecent++;
    memmove(roll.recent+1, roll.recent, (roll.nrecent-1)*sizeof(roll.recent[0]));
    roll.recent[0].no = roll.shot;
    fos_port_clock(roll.recent[0].time, sizeof(roll.recent[0].time));
    snprintf(roll.recent[0].fstop, sizeof(roll.recent[0].fstop), "%s", aperture);
    save_state();
    return 1;
}

void mf_live_viewfinder(void)
{
    static unsigned char chart[sizeof(rgb)];
    FILE *file = fopen("source/view.rgb", "rb");
    if (!file) return;
    size_t got = fread(chart, 1, sizeof(chart), file);
    fclose(file);
    if (got != sizeof(chart)) return;
    struct fos_hud_palette palette = {0, 2, 1, 8, 12, {0}};
    for (int i = 0; i <= 100; i++) palette.gray[i] = 38 + i*41/100;
    if (roll.loaded) {
        struct fos_lab_frame frames[FOS_MAX_FRAMES];
        int recovered = fos_lab_frames(roll.number, frames, FOS_MAX_FRAMES);
        if (recovered > roll.shot && recovered <= roll.exposures) {
            roll.shot = recovered;
            roll.need_wind = settings[FS_WIND] && recovered < roll.exposures;
            save_state();
        }
    }
    while (!window_closed()) {
        int key = window_key();
        if (key == FK_HOME || key == FK_MENU || key == FK_PLAY) {
            fos_port_palette();
            fos_ui_run(key == FK_PLAY ? FOS_OPEN_PRINTS : FOS_OPEN_HOME);
            continue;
        }
        if (key == 0x400 && expose() && roll.shot == roll.exposures) {
            fos_port_palette();
            fos_ui_run(FOS_OPEN_END);
            continue;
        }
        if (key == FK_SET && roll.need_wind) { roll.need_wind = 0; save_state(); }
        struct fos_hud h = {0};
        h.lit = settings[FS_LEDS];
        h.blink = (now_ms/350) & 1;
        h.meter = 1;
        h.fstop = h.want = settings[FS_FSTOP];
        h.widest = settings[FS_LENS_WIDE];
        strcpy(h.shutter, "125");
        h.frame = roll.shot;
        h.exposures = roll.exposures;
        h.finished = roll.loaded && roll.shot >= roll.exposures;
        h.need_wind = roll.need_wind;
        h.focus_screen = settings[FS_FOCUS];
        h.film = roll.loaded ? fos_films[roll.film].name : "";
        h.iso = roll.loaded ? fos_films[roll.film].iso : 0;
        h.style = settings[FS_HUD_STYLE];
        h.batt = settings[FS_HUD_BATT] ? 82 : -1;
        h.batt_exact = 1;
        memset(screen, 0, sizeof(screen));
        if (settings[FS_HUD]) fos_hud_draw(screen, FOS_W, &h, &palette);
        memcpy(rgb, chart, sizeof(rgb));
        for (size_t i = 0; i < sizeof(screen); i++) {
            int k = screen[i];
            if (!k) continue;
            int gray = k == 1 ? 255 : k >= 38 && k <= 79 ? (k-38)*255/41 : 0;
            rgb[3*i] = k == 8 ? 240 : k == 12 ? 120 : gray;
            rgb[3*i+1] = rgb[3*i+2] = k == 8 ? 30 : k == 12 ? 12 : gray;
        }
        window_present(rgb, FOS_W, FOS_H);
        usleep(40000);
        now_ms += 40;
    }
}
