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
#include "keyboard.h"
#include "module_load.h"
#include "mf_collector.h"
#include "mf_prompt.h"
#include "mf_store.h"

static struct mf_prompt prompt;
static volatile int announced;

#define STARTING "A/" MF_CAPTURE_ROOT "/START.DAT"
static int starting;
static uint32_t started_at;

/* The module asks once, as it starts. */
static int page_opened(void)
{
    int was = announced;
    announced = 0;
    return was;
}

const struct mf_capture_api mf_capture = {
    MF_CAPTURE_MAGIC, MF_CAPTURE_API, sizeof(struct mf_capture_api),
    mf_collector_arm, mf_collector_status, page_opened
};

static uint32_t opened, opened_tick;

void mf_capture_boot(void)
{
    mf_collector_boot("A/");
    /* The last opening at power-on never got going: leave it out once, so
     * that a fault there cannot lock the camera in it. */
    if (mf_store_size(STARTING) >= 0) {
        prompt.start = -1;
        mf_store_remove(STARTING);
    }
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

static int shooting_screen(void)
{
    return camera_info.state.mode_rec && camera_info.state.gui_mode_none &&
           canon_menu_active == (int)&canon_menu_active - 4 && !canon_shoot_menu_active;
}

/* As CHDK's script_autostart() and its start-up module_run(), from the same task. */
static void open_page(int last, uint32_t now)
{
    struct mf_capture_view v;
    mf_collector_view(&v);
    int quiet = shooting_screen() && !camera_info.state.is_shutter_half_press && !shooting_in_progress() &&
                !camera_info.state.state_kbd_script_run && !beeps &&
                !prompt.held && !kbd_is_key_pressed(KEY_SET) && prompt.play <= 0;   /* or the page would take the press as an answer */
    int mode = camera_info.state.gui_mode;
    int screen = camera_info.state.gui_mode_none ? MF_SCREEN_SHOOTING :
                 mode == GUI_MODE_MODULE || mode == GUI_MODE_MBOX ? MF_SCREEN_PAGE : MF_SCREEN_LEFT;
    int what = mf_prompt_step(&prompt, &v, last, quiet, screen, now);
    if (what == MF_PAGE_CLOSE) exit_alt();      /* back to shooting, not to <ALT> */
    if (starting && (screen != MF_SCREEN_PAGE || now - started_at > 3000)) {
        mf_store_remove(STARTING);
        starting = 0;
    }
    if (what != MF_PAGE_OPEN) {
        if (!mf_prompt_start(&prompt, &v, quiet, !camera_info.state.gui_mode_none ||
                             camera_info.state.is_shutter_half_press, now)) return;
        if (!mf_store_write(STARTING, "1", 1)) { prompt.open = 0; return; }
        starting = 1;
        started_at = now;
    }
    enter_alt();
    gui_activate_alt_mode();
    announced = prompt.open;
    module_run("mfilmcap.flt");
}

int mf_capture_key(void)
{
    struct mf_capture_view v;
    mf_collector_view(&v);
    uint32_t now = get_tick_count();
    int free = shooting_screen() && !camera_info.state.is_shutter_half_press && !camera_info.state.state_kbd_script_run;
    int what = mf_prompt_set(&prompt, &v, kbd_is_key_pressed(KEY_SET) != 0, free, now);
    if (what == MF_SET_WIND) mf_collector_wind();
    /* Not when PLAY is the button that enters <ALT>, as it is by default. */
    int play = conf.alt_mode_button != KEY_PLAYBACK &&
               mf_prompt_play(&prompt, &v, kbd_is_key_pressed(KEY_PLAYBACK) != 0, free, now);
    return what != MF_SET_PASS || play;
}

void mf_capture_service(void)
{
    int now = get_tick_count();
    int ended = 0;
    struct mf_capture_event e;
    mf_collector_service(now, format_time);
    if (mf_collector_event(&e)) {
        ended = e.beeps >= 2;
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
    open_page(ended, now);
}

/* A plain count in CHDK's font. The original viewfinder needs the film OS
 * fonts, which are too large to stay resident. */
void mf_capture_draw(void)
{
    static int drawn;
    struct mf_capture_view v;
    char text[32];
    mf_collector_view(&v);
    int warning = warn_until && get_tick_count() - warn_until < 0;
    int visible = v.loaded && shooting_screen() && (warning || !(v.options & MF_HIDE_COUNT));
    if (!visible) {
        if (drawn) gui_set_need_restore();
        drawn = 0;
        return;
    }
    if (warning)
        sprintf(text, last.past_end ? "ROLL IS FULL" : "FRAME %d: NO RAW", (int)last.frame);
    else {
        warn_until = 0;
        if (!v.known) sprintf(text, "ROLL %03d  --/%d", (int)v.roll, (int)v.exposures);
        else if (v.finished) sprintf(text, "ROLL %03d  END", (int)v.roll);
        else sprintf(text, "ROLL %03d  %d/%d%s", (int)v.roll, (int)v.taken + 1, (int)v.exposures,
                     v.need_wind && get_tick_count() / 400 % 2 ? "  WIND" : "");
    }
    int n = strlen(text);
    while (n < 23) text[n++] = ' ';     /* covers the longest text drawn before */
    text[n] = 0;
    draw_string(camera_screen.disp_left + FONT_WIDTH, camera_screen.height - 3 * FONT_HEIGHT, text,
                MAKE_COLOR(COLOR_BLACK, COLOR_WHITE));
    drawn = 1;
}
