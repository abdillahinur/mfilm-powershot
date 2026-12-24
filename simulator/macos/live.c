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
