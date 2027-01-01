/* Roll actions and receipt reconciliation in the companion module. It loads
 * only on the experimental core, which exports mf_capture. GPL-2.0-or-later. */
#include "compat.h"
#include "file_counter.h"
#include "clock.h"
#include "shooting.h"
#include "capture.h"
#include "mf_collector.h"
#include "mf_reconcile.h"

#define CARD "A/"
#define DRAIN_MS 3000

int mf_capture_roll_ended;

static int interface_ok(void)
{
    return mf_capture.magic == MF_CAPTURE_MAGIC && mf_capture.version == MF_CAPTURE_API &&
           mf_capture.size == sizeof(struct mf_capture_api);
}

static int roll_id(const struct fos_roll *r, struct mf_roll_id *id)
{
    memset(id, 0, sizeof(*id));
    if (r->film < 0 || r->film >= fos_nfilms || strlen(fos_films[r->film].key) >= sizeof(id->key)) return 0;
    id->loaded = 1;
    id->number = r->number;
    id->film = r->film;
    id->exposures = r->exposures;
    strcpy(id->key, fos_films[r->film].key);
    memcpy(id->loaded_at, r->loaded_at, sizeof(id->loaded_at));
    return mf_roll_valid(id);
}

/* The collector writes receipts from CHDK's own task. */
static int drain(void)
{
    struct mf_capture_status s;
    int start = get_tick_count();
    for (;;) {
        mf_capture.status(&s);
        if (!s.pending) return 1;
        if (get_tick_count() - start > DRAIN_MS) return 0;
        msleep(20);
    }
}

static int reconcile(struct fos_roll *r, const char *note)
{
    struct mf_roll_id id;
    struct mf_reconciled found;
    char line[160], path[32];
    if (!roll_id(r, &id)) return 0;
    if (!drain()) fos_port_log("capture: receipts are still waiting for the card");
    struct mf_reconcile_work *work = fos_port_alloc(sizeof(*work));
    if (!work) { fos_port_log("capture: no memory to read the receipts"); return 0; }
    memset(path, 0, sizeof(path));
    get_target_dir_name(path);          /* "A/DCIM/101___12" */
    const char *folder = strlen(path) == 15 && !strncmp(path, CARD "DCIM/", 7) ? path + 7 : 0;
    int ok = mf_reconcile(CARD, &id, folder, r->shot, note, &found, work);
    fos_port_free(work);
    snprintf(line, sizeof(line), "capture: roll %03d frames %d new %d damaged %d lost %d extra %d conflicts %d",
             r->number, found.shot, found.added, found.damaged, found.lost, found.extra, found.conflicts);
    fos_port_log(line);
    snprintf(line, sizeof(line), "capture: new DNG ok %d none %d missing %d bad %d shared %d; JPEG seen %d waiting %d shared %d",
             found.dng[MF_FILE_PRESENT], found.dng[MF_FILE_NONE], found.dng[MF_FILE_MISSING], found.dng[MF_FILE_BAD],
             found.dng[MF_FILE_SHARED], found.jpeg[MF_FILE_PRESENT], found.jpeg[MF_FILE_MISSING], found.jpeg[MF_FILE_SHARED]);
    fos_port_log(line);
    if (!ok) fos_port_log("capture: a roll log disagrees with the receipts or could not be written");
    /* Losing receipts must not wind the film back. */
    if (found.shot > r->shot) {
        r->shot = found.shot;
        r->nrecent = found.nrecent;
        memset(r->recent, 0, sizeof(r->recent));
        for (int i = 0; i < found.nrecent && i < FOS_RECENT; i++) {
            r->recent[i].no = found.recent[i].no;
            memcpy(r->recent[i].time, found.recent[i].time, sizeof(r->recent[i].time));
            memcpy(r->recent[i].fstop, found.recent[i].fstop, sizeof(r->recent[i].fstop));
        }
    }
    return ok;
}

static int arm(const struct mf_state *s)
{
    struct mf_roll_id id;
    if (!s->roll.loaded) return mf_capture.arm(0);
    if (!roll_id(&s->roll, &id)) return 0;
    id.options = (s->settings[FS_HUD] ? 0 : MF_HIDE_COUNT) | (s->settings[FS_WIND] ? 0 : MF_NO_WIND);
    return mf_capture.arm(&id);
}

int mf_capture_resume(struct mf_state *s)
{
    struct fos_roll *r = &s->roll;
    int before = r->shot;
    mf_capture_roll_ended = 0;
    if (!interface_ok()) { fos_port_log("capture: the core's interface differs; exposures are not counted"); return 0; }
    if (r->number > 0 && r->loaded_at[0]) reconcile(r, 0);
    if (!arm(s)) fos_port_log("capture: could not arm the collector; new exposures join no roll");
    /* Just ended, or asked for with SET at the end of the roll. */
    mf_capture_roll_ended = (mf_capture.opened() || before < r->exposures) && r->loaded && r->shot >= r->exposures;
    return r->shot != before;
}

static void now(char *out, int size, const char *format)
{
    strftime(out, (unsigned)size, format, get_localtime());
}

static int log_entry(void *ctx, const char *name, int is_dir)
{
    const char **wanted = ctx;
    if (is_dir || strlen(name) != 12) return 1;
    for (int i = 0; i < 12; i++) if (toupper(name[i]) != (*wanted)[i]) return 1;
    *wanted = 0;
    return 0;
}

static int dcim_entry(void *ctx, const char *name, int is_dir)
{
    const char **wanted = ctx;
    char path[32];
    if (!is_dir || strlen(name) != 8) return 1;
    snprintf(path, sizeof(path), CARD "DCIM/%s", name);
    fos_port_list(path, log_entry, ctx);
    return *wanted != 0;
}

/* Upstream's load_roll() rule: the next number without a log on the card. */
static int free_number(int number)
{
    for (int tries = 0; tries < 999; tries++) {
        char name[16];
        const char *wanted = name;
        number = number % 999 + 1;
        snprintf(name, sizeof(name), "ROLL_%03d.TXT", number);
        if (fos_port_list(CARD "DCIM", dcim_entry, &wanted) < 0) return 0;
        if (wanted) return number;
    }
    return 0;
}

int mf_capture_rewind(struct mf_state *s, int (*save)(void))
{
    struct fos_roll *r = &s->roll, before = s->roll;
    char when[24], note[100];
    if (!r->loaded) return 1;
    if (!interface_ok() || !mf_capture.arm(0)) {
        fos_port_log("capture: rewind refused, the collector could not be stopped");
        return 0;
    }
    reconcile(r, 0);
    now(when, sizeof(when), "%Y-%m-%d %H:%M:%S");
    snprintf(note, sizeof(note), "rewound %s after %d of %d frames", when, r->shot, r->exposures);
    reconcile(r, note);
    r->loaded = r->need_wind = 0;
    if (save()) return 1;
    *r = before;
    if (!arm(s)) fos_port_log("capture: collector left disarmed after a failed rewind");
    return 0;
}

/* Upstream's apply_film() as far as pinned CHDK reaches: the ISO, at Canon's
 * nearest full stop. CHDK has no accessor for a Kelvin white balance, contrast
 * or saturation; those only change the JPEG Canon makes, not the negative. */
static void apply_film(int film)
{
    int iso = fos_films[film].iso;
    if (iso >= 50) shooting_set_iso_mode(iso);      /* below 50 CHDK takes it for a table id */
}

void mf_capture_reapply(const struct mf_state *s)
{
    if (s->roll.loaded && s->roll.film >= 0 && s->roll.film < fos_nfilms) apply_film(s->roll.film);
}

void mf_capture_settings(const struct mf_state *s)
{
    if (interface_ok() && s->roll.loaded && !arm(s)) fos_port_log("capture: viewfinder settings not stored; no roll is armed");
}

int mf_capture_load(struct mf_state *s, int film, int exposures, int (*save)(void))
{
    if (!mf_capture_rewind(s, save)) return 0;
    struct fos_roll *r = &s->roll, before = s->roll;
    int number = free_number(r->number);
    if (!number) { fos_port_log("capture: no free roll number, or DCIM is unreadable"); return 0; }
    memset(r, 0, sizeof(*r));
    r->loaded = 1;
    r->number = number;
    r->film = film;
    r->exposures = exposures;
    now(r->loaded_at, sizeof(r->loaded_at), "%Y-%m-%d %H:%M");
    /* State first: armed receipts always belong to a roll the state knows. */
    if (!save()) { *r = before; return 0; }
    if (!arm(s)) fos_port_log("capture: could not arm the collector; new exposures join no roll");
    reconcile(r, 0);                    /* writes the log's header */
    apply_film(film);
    return 1;
}
