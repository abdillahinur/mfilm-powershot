/* Resident adapter between pinned CHDK r5560 and the portable collector.
 * Uses CHDK's own accessors only; no firmware address is added here.
 * GPL-2.0-or-later. */
#include "platform.h"
#include "camera_info.h"
#include "stdlib.h"
#include "shooting.h"
#include "gui.h"
#include "gui_draw.h"
#include "gui_osd.h"
#include "sound.h"
#include "palette.h"
#include "mf_capture_chdk.h"
#include "mf_collector.h"

const struct mf_capture_api mf_capture = {
    MF_CAPTURE_MAGIC, MF_CAPTURE_API, sizeof(struct mf_capture_api),
    mf_collector_arm, mf_collector_status
};

static uint32_t opened, opened_tick;

void mf_capture_boot(void)
{
    mf_collector_boot("A/");
}

void mf_capture_begin(void)
{
    /* dng.c capture_data_for_exif() consumes shutter_open_time. */
    opened = camera_info.state.shutter_open_time;
    opened_tick = camera_info.state.shutter_open_tick_count;
    if (!opened) {
        opened = time(NULL);
        opened_tick = get_tick_count();
    }
}

void mf_capture_note(int raw, const char *path)
{
    /* Static: the hook runs on spytask's stack below raw_process(). */
    static struct mf_exposure e;
    static char jpeg[MF_JPEG_CANDIDATE];
    char folder[32];                    /* the size raw.c gives the same call */
    short orientation = 0;
    get_target_dir_name(folder);
    folder[sizeof(folder) - 1] = 0;
    e.file_number = get_target_file_num();
    sprintf(jpeg, "%s/IMG_%04d.JPG", folder, (int)e.file_number);
    get_property_case(camera_info.props.orientation_sensor, &orientation, sizeof(orientation));
    e.raw = raw;
    e.raw_bytes = camera_sensor.raw_size;
    e.tv96 = shooting_get_tv96();
    e.av96 = shooting_get_av96();
    /* f-number times 1000 in CHDK */
    e.fnumber100 = (shooting_get_aperture_from_av96(e.av96) + 5) / 10;
    e.iso = shooting_get_iso_market();
    e.focal = get_focal_length(shooting_get_zoom());
    e.orientation = orientation;
    e.tick = opened_tick;
    e.time = opened;
    e.dng = path;
    e.jpeg = jpeg;
    mf_collector_note(&e);
}

static void format_time(char out[MF_LOADED_BYTES], uint32_t when)
{
    time_t t = when;
    memset(out, 0, MF_LOADED_BYTES);
    strftime(out, MF_LOADED_BYTES, "%Y-%m-%d %H:%M:%S", localtime(&t));
}

static struct mf_capture_event last;
static int warn_until, beeps, beep_at;

void mf_capture_service(void)
{
    int now = get_tick_count();
    struct mf_capture_event e;
    mf_collector_service(now, format_time);
    if (mf_collector_event(&e)) {
        last = e;
        beeps = e.beeps;
        beep_at = now;
        if (e.no_raw || e.past_end) warn_until = now + 5000;
    }
    if (beeps && now - beep_at >= 0) {
        play_sound(4);                  /* CHDK's short beep */
        beeps--;
        beep_at = now + 200;
    }
}

/* A plain count in CHDK's font. The original viewfinder needs the film OS
 * fonts, which are too large to stay resident. */
void mf_capture_draw(void)
{
    static int drawn;
    struct mf_capture_view v;
    char text[32];
    mf_collector_view(&v);
    int visible = v.loaded && camera_info.state.mode_rec && camera_info.state.gui_mode_none &&
                  canon_menu_active == (int)&canon_menu_active - 4 && !canon_shoot_menu_active;
    if (!visible) {
        if (drawn) gui_set_need_restore();
        drawn = 0;
        return;
    }
    if (warn_until && get_tick_count() - warn_until < 0)
        sprintf(text, last.past_end ? "ROLL IS FULL" : "FRAME %d: NO RAW", (int)last.frame);
    else {
        warn_until = 0;
        if (!v.known) sprintf(text, "ROLL %03d  --/%d", (int)v.roll, (int)v.exposures);
        else if (v.finished) sprintf(text, "ROLL %03d  END", (int)v.roll);
        else sprintf(text, "ROLL %03d  %d/%d", (int)v.roll, (int)v.taken + 1, (int)v.exposures);
    }
    int n = strlen(text);
    while (n < 17) text[n++] = ' ';     /* covers the longest text drawn before */
    text[n] = 0;
    draw_string(camera_screen.disp_left + FONT_WIDTH, camera_screen.height - 3 * FONT_HEIGHT, text,
                MAKE_COLOR(COLOR_BLACK, COLOR_WHITE));
    drawn = 1;
}
