/* Resident capture collector. GPL-2.0-or-later.
 *
 * One task (CHDK's spytask) calls note() inside the RAW hook and service()
 * after the hook is released. The companion module's task calls arm() and
 * status(). note() copies values and does no I/O; the collector never keeps a
 * pointer into camera memory. */
#ifndef MF_COLLECTOR_H
#define MF_COLLECTOR_H
#include "mf_receipt.h"

#define MF_PENDING 6

struct mf_exposure {
    int32_t raw, raw_bytes, file_number, tv96, av96, fnumber100, iso, focal, orientation;
    uint32_t tick, time;        /* when the exposure began; time is the camera's clock */
    const char *dng;            /* copied by note(); ignored unless raw is SAVED */
    const char *jpeg;           /* expected Canon path */
};

struct mf_capture_status {
    int32_t armed, roll;        /* the roll new exposures are stamped with */
    int32_t pending;            /* noted, receipt not yet on the card */
    int32_t written, duplicates;
    int32_t collisions;         /* damaged or foreign files found in a roll folder */
    int32_t ignored;            /* exposures with no roll loaded */
    int32_t lost;               /* exposures dropped: the queue or the roll folder was full */
    int32_t failures;           /* receipt writes that will be retried */
};

/* card: "A/" on the camera. Restores the arming record; call before note(). */
void mf_collector_boot(const char *card);
void mf_collector_note(const struct mf_exposure *e);
/* At most one receipt per call. format turns a clock value into
 * "YYYY-MM-DD HH:MM:SS". Returns the number still pending. */
int mf_collector_service(uint32_t now_ms, void (*format)(char out[MF_LOADED_BYTES], uint32_t time));

/* r NULL or not loaded: stop stamping. 1 once the choice survives a reboot; on
 * 0 nothing is stamped until arm() succeeds. */
int mf_collector_arm(const struct mf_roll_id *r);
void mf_collector_status(struct mf_capture_status *out);

/* What the photographer should see and hear. Same task as note(). */
struct mf_capture_view {
    int32_t loaded, roll, exposures;
    int32_t known;              /* 0 until the roll's folder has been read after a boot */
    int32_t taken;              /* frames used, those still waiting for the card included */
    int32_t finished;
    int32_t need_wind;          /* since the last frame; not kept over a reboot */
    int32_t options;
};
/* One per exposure whose receipt reached the card; 0 when there is none. */
struct mf_capture_event {
    int32_t frame, beeps;       /* upstream: 1 past the end or without RAW, 2 for the last frame */
    int32_t no_raw, past_end;
};
void mf_collector_view(struct mf_capture_view *out);
int mf_collector_event(struct mf_capture_event *out);
void mf_collector_wind(void);

/* The object the experimental core exports to the companion module. */
#define MF_CAPTURE_MAGIC 0x4341464d     /* "MFAC" */
/* The screen asked for when the core opens the module, as upstream's FOS_OPEN_*. */
enum { MF_OPEN_NONE, MF_OPEN_END, MF_OPEN_SHELF, MF_OPEN_BOOT, MF_OPEN_BOOT_LV, MF_OPEN_PRINTS };

#define MF_CAPTURE_API 3
struct mf_capture_api {
    uint32_t magic, version, size;
    int (*arm)(const struct mf_roll_id *r);
    void (*status)(struct mf_capture_status *out);
    int (*opened)(void);        /* MF_OPEN_*, once: why the core opened the module */
};
extern const struct mf_capture_api mf_capture;
#endif
