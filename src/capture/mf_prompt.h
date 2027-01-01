/* When the end-of-roll page opens and what SET does while shooting. No camera
 * calls, so the host tests run the same code. GPL-2.0-or-later. */
#ifndef MF_PROMPT_H
#define MF_PROMPT_H
#include "mf_collector.h"

#define MF_END_QUIET_MS 1500    /* upstream: a moment after the last frame */

enum { MF_SCREEN_SHOOTING, MF_SCREEN_PAGE, MF_SCREEN_LEFT };    /* LEFT: back in ALT after the page */
enum { MF_PAGE_KEEP, MF_PAGE_OPEN, MF_PAGE_CLOSE };
enum { MF_SET_PASS, MF_SET_KEEP, MF_SET_WIND, MF_SET_END };     /* all but PASS hide the button from Canon */

struct mf_prompt {
    uint32_t at;
    int due, open;
    int held;                   /* SET is ours until it is let go */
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
    if (last) { p->due = 1; p->at = now + MF_END_QUIET_MS; }
    if (!v->finished) p->due = 0;
    if (!p->due || !quiet || (int32_t)(now - p->at) < 0) return MF_PAGE_KEEP;
    p->due = 0;
    p->open = 1;
    return MF_PAGE_OPEN;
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
    p->due = 1;
    p->at = now;
    return MF_SET_END;
}
#endif
