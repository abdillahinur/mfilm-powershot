/* When the module opens by itself and what SET does while shooting. No camera
 * calls, so the host tests run the same code. GPL-2.0-or-later. */
#ifndef MF_PROMPT_H
#define MF_PROMPT_H
#include "mf_collector.h"

#define MF_END_QUIET_MS 1500    /* upstream: a moment after the last frame */

#define MF_PLAY_WITHIN_MS 2000  /* later than this the press is forgotten */
#define MF_START_WITHIN_MS 15000 /* upstream: for the camera to reach the shooting screen */
#define MF_START_STILL_MS 300

enum { MF_SCREEN_SHOOTING, MF_SCREEN_PAGE, MF_SCREEN_LEFT };    /* LEFT: back in ALT after the page */
enum { MF_PAGE_KEEP, MF_PAGE_OPEN, MF_PAGE_CLOSE };
enum { MF_SET_PASS, MF_SET_KEEP, MF_SET_WIND, MF_SET_END };     /* all but PASS hide the button from Canon */

struct mf_prompt {
    uint32_t at;
    int due, open;              /* due: MF_OPEN_END or MF_OPEN_PRINTS, from at on */
    uint32_t booted, still;
    int start;                  /* 0 not looked at, 1 waiting, -1 settled for this power-on */
    int held, play;             /* SET, PLAY: 1 ours until it is let go, -1 Canon's */
};

/* last: the roll's last frame was just recorded. quiet: nothing else is going on. */
static inline int mf_prompt_step(struct mf_prompt *p, const struct mf_capture_view *v, int last, int quiet,
                                 int screen, uint32_t now)
{
    if (p->open) {
        if (screen == MF_SCREEN_PAGE) return MF_PAGE_KEEP;
        p->open = 0;
        return screen == MF_SCREEN_LEFT ? MF_PAGE_CLOSE : MF_PAGE_KEEP;
    }
    if (last) { p->due = MF_OPEN_END; p->at = now + MF_END_QUIET_MS; }
    if (p->due == MF_OPEN_END && !v->finished) p->due = 0;
    if (p->due == MF_OPEN_PRINTS && (int32_t)(now - p->at) > MF_PLAY_WITHIN_MS) p->due = 0;
    if (!p->due || !quiet || (int32_t)(now - p->at) < 0) return MF_PAGE_KEEP;
    p->open = p->due;
    p->due = 0;
    return MF_PAGE_OPEN;
}

/* At power-on, once: what to open, if anything. touched: the photographer got there first. */
static inline int mf_prompt_start(struct mf_prompt *p, const struct mf_capture_view *v, int quiet, int touched,
                                  uint32_t now)
{
    if (p->start < 0) return MF_OPEN_NONE;
    if (!p->start) { p->start = 1; p->booted = p->still = now; }
    if (touched || now - p->booted > MF_START_WITHIN_MS) { p->start = -1; return MF_OPEN_NONE; }
    if (!quiet || (v->loaded && !v->known)) { p->still = now; return MF_OPEN_NONE; }
    if (now - p->still < MF_START_STILL_MS) return MF_OPEN_NONE;
    p->start = -1;
    int when = v->options >> MF_START_SHIFT & MF_START_MASK, name = (v->options & MF_BOOT_NAME) != 0;
    int shelf = when == 2 || (when == 1 && !(v->loaded && !v->finished));
    int what = !when ? MF_OPEN_NONE : shelf ? name ? MF_OPEN_BOOT : MF_OPEN_SHELF : name ? MF_OPEN_BOOT_LV : MF_OPEN_NONE;
    if (what) p->open = what;
    return what;
}

/* pressed: SET is down; free: the plain shooting screen, and no half-press. */
static inline int mf_prompt_set(struct mf_prompt *p, const struct mf_capture_view *v, int pressed, int free,
                                uint32_t now)
{
    if (!pressed) { p->held = 0; return MF_SET_PASS; }
    if (p->held) return p->held > 0 ? MF_SET_KEEP : MF_SET_PASS;
    p->held = -1;               /* a press that began as Canon's stays Canon's */
    if (!free || p->open || !(v->finished || v->need_wind)) return MF_SET_PASS;
    p->held = 1;
    if (!v->finished) return MF_SET_WIND;
    p->due = MF_OPEN_END;
    p->at = now;
    return MF_SET_END;
}

/* Upstream: PLAY shows the prints, never Canon's playback of what is not
 * developed. 1 hides the button from Canon. */
static inline int mf_prompt_play(struct mf_prompt *p, const struct mf_capture_view *v, int pressed, int free,
                                 uint32_t now)
{
    if (!pressed) { p->play = 0; return 0; }
    if (!p->play) {
        p->play = free && !p->open && v->options & MF_PLAY_PRINTS ? 1 : -1;
        if (p->play > 0) { p->due = MF_OPEN_PRINTS; p->at = now; }
    }
    return p->play > 0;
}
#endif
