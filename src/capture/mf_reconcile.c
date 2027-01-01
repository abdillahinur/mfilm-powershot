/* GPL-2.0-or-later. */
#include "mf_reconcile.h"
#include "mf_store.h"
#include "mf_libc.h"

enum { ABSENT, DAMAGED, DUPLICATE, GOOD };

/* ".../101___12/CRW_0001.DNG": the eight-character folder the darkroom scans.
 * A DNG under A/RAW is listed in the DCIM folder of the same name. */
static int folder_of(const struct mf_receipt *r, char out[9])
{
    const char *path = r->dng[0] ? r->dng : r->jpeg;
    const char *name = strrchr(path, '/');
    if (!name || name - path < 9 || name[-9] != '/') return 0;
    memcpy(out, name - 8, 8);
    out[8] = 0;
    return out[0] >= '1' && out[0] <= '9';
}

static void format_fstop(char out[6], int f100)
{
    char text[32] = "";     /* a valid receipt needs at most three characters */
    if (!f100) strcpy(text, "?");
    else if (f100 >= 1000) sprintf(text, "%d", f100 / 100);
    else sprintf(text, "%d.%d", f100 / 100, f100 / 10 % 10);
    text[5] = 0;
    memcpy(out, text, 6);
}

static int event_hash(const struct mf_receipt *r, uint32_t *out)
{
    /* The encoded receipt without its place on the roll is the event. */
    struct mf_receipt event = *r;
    uint8_t bytes[MF_RECEIPT_BYTES];
    event.sequence = 1;
    event.lost = 0;
    if (!mf_receipt_encode(&event, bytes)) return 0;
    /* Excluding the trailer: a CRC over its own CRC is the same for all. */
    *out = mf_receipt_hash(bytes, sizeof(bytes) - 4);
    return 1;
}

static int observe(const char *path, int least, const uint8_t *magic, int count)
{
    uint8_t head[4];
    if (!path[0]) return MF_FILE_NONE;
    long size = mf_store_size(path);
    if (size < 0) return MF_FILE_MISSING;
    if (size < least || size < count || mf_store_peek(path, head, count) != count || memcmp(head, magic, count))
        return MF_FILE_BAD;
    return MF_FILE_PRESENT;
}

/* 1 good, 0 damaged or not this roll's, MF_STORE_ABSENT. */
static int read_receipt(struct mf_reconcile_work *w, const struct mf_roll_id *roll, int i)
{
    uint8_t bytes[MF_RECEIPT_BYTES];
    char path[48];
    mf_receipt_path(path, sizeof(path), w->receipts, i + 1, "MFR");
    int n = mf_store_read(path, bytes, sizeof(bytes));
    if (n == MF_STORE_ABSENT) return n;
    return mf_receipt_decode(&w->receipt, bytes, n) && w->receipt.sequence == i + 1 &&
           mf_receipt_same_roll(&w->receipt.roll, roll);
}

static void load(struct mf_reconcile_work *w, const struct mf_roll_id *roll, int checked)
{
    static const uint8_t tiff[] = {'I', 'I', 42, 0}, soi[] = {0xff, 0xd8, 0xff};
    for (int i = 0; i < MF_ROLL_RECEIPTS; i++) {
        struct mf_receipt_entry *e = &w->entries[i];
        const struct mf_receipt *r = &w->receipt;
        memset(e, 0, sizeof(*e));
        int found = read_receipt(w, roll, i);
        /* A damaged receipt still marks an exposure: its number is not reused. */
        e->state = found == MF_STORE_ABSENT ? ABSENT : DAMAGED;
        if (found != 1 || !event_hash(r, &e->event)) continue;
        e->state = GOOD;
        for (int j = 0; j < i; j++)
            if (w->entries[j].state == GOOD && w->entries[j].event == e->event) e->state = DUPLICATE;
        e->lost = r->lost;
        e->dng_name = mf_receipt_hash(r->dng, (int)strlen(r->dng));
        e->jpeg_name = mf_receipt_hash(r->jpeg, (int)strlen(r->jpeg));
        memcpy(e->time, r->taken + 11, 5);
        format_fstop(e->fstop, r->fnumber100);
        if (!folder_of(r, e->folder)) e->folder[0] = 0;
        e->dng = e->jpeg = MF_FILE_UNCHECKED;
        if (e->state != GOOD || i < checked) continue;
        e->dng = observe(r->dng, r->raw_bytes, tiff, 4);
        e->jpeg = observe(r->jpeg, 4, soi, 3);
    }
    /* One file cannot be two exposures; which one it is, is not known here. */
    for (int i = 0; i < MF_ROLL_RECEIPTS; i++)
        for (int j = 0; j < MF_ROLL_RECEIPTS; j++) {
            struct mf_receipt_entry *e = &w->entries[i], *o = &w->entries[j];
            if (i == j || e->state != GOOD || o->state != GOOD) continue;
            if (e->dng == MF_FILE_PRESENT && o->dng_name == e->dng_name) e->dng = MF_FILE_SHARED;
            if (e->jpeg == MF_FILE_PRESENT && o->jpeg_name == e->jpeg_name) e->jpeg = MF_FILE_SHARED;
        }
}

static void frame_line(const struct mf_receipt *r, char out[160])
{
    char fstop[6], name[MF_DNG_PATH];
    const char *path = r->dng[0] ? r->dng : r->jpeg;
    strcpy(name, strrchr(path, '/') + 1);
    /* No negative: the darkroom looks for the .DNG, then reports Canon's .JPG. */
    if (!r->dng[0] && strrchr(name, '.')) strcpy(strrchr(name, '.'), ".DNG");
    format_fstop(fstop, r->fnumber100);
    sprintf(out, "%d  %s  %s  f/%s\n", (int)r->sequence, name, r->taken, fstop);
}

static int line_length(const char *s)
{
    int n = 0;
    while (s[n] && s[n] != '\n') n++;
    return n;
}

static int value_matches(const char *line, const char *key, const char *value, int count)
{
    int n = (int)strlen(key);
    return !strncmp(line, key, n) && !strncmp(line + n, value, count) &&
           (line_length(line + n) == count || !strcmp(key, "loaded = "));
}

/* 1 this roll's log, 0 no header yet, -1 another roll's. */
static int header_state(const char *log, const struct mf_roll_id *roll)
{
    int film = 0, loaded = 0;
    for (const char *p = log; *p; ) {
        if (!strncmp(p, "film = ", 7)) {
            if (!value_matches(p, "film = ", roll->key, (int)strlen(roll->key))) return -1;
            film = 1;
        } else if (!strncmp(p, "loaded = ", 9)) {
            if (!value_matches(p, "loaded = ", roll->loaded_at, 16)) return -1;
            loaded = 1;
        }
        p += line_length(p);
        if (*p) p++;
    }
    return film && loaded;
}

/* 1 the same line is there, -1 the frame number is there with other content. */
static int find_frame(const char *log, const char *line)
{
    int n = line_length(line), result = 0;
    for (const char *p = log; *p; ) {
        int m = line_length(p);
        if (m == n && !strncmp(p, line, n)) return 1;
        int d = 0;
        while (p[d] >= '0' && p[d] <= '9' && p[d] == line[d]) d++;
        if (d && p[d] == ' ' && line[d] == ' ') result = -1;
        p += m;
        if (*p) p++;
    }
    return result;
}

static int append(char *log, const char *text)
{
    int n = (int)strlen(log), m = (int)strlen(text);
    if (n + m > MF_LOG_BYTES) return 0;
    memcpy(log + n, text, m + 1);
    return 1;
}

static int read_log(const char *path, char *out)
{
    int n = mf_store_read(path, out, MF_LOG_BYTES);
    out[n > 0 ? n : 0] = 0;
    return n;
}

static int update_log(const char *card, const struct mf_roll_id *roll, const char *folder, int first,
                      const char *note, struct mf_reconciled *out, struct mf_reconcile_work *w)
{
    char dir[40], path[64], fresh[64], line[160];
    sprintf(dir, "%sDCIM", card);
    if (!mf_store_mkdir(dir)) return 0;
    sprintf(dir, "%sDCIM/%s", card, folder);
    if (!mf_store_mkdir(dir)) return 0;
    sprintf(path, "%s/ROLL_%03d.TXT", dir, (int)roll->number);
    sprintf(fresh, "%s/ROLL_%03d.NEW", dir, (int)roll->number);

    int n = read_log(path, w->old_log), exists = n >= 0;
    if (n == MF_STORE_ERROR) { out->conflicts++; return 0; }
    /* Interrupted between removing the old log and naming the new one. */
    if (!exists && (read_log(fresh, w->old_log) < 0 || header_state(w->old_log, roll) != 1)) w->old_log[0] = 0;
    int header = header_state(w->old_log, roll);
    if (header < 0) { out->conflicts++; return 0; }
    strcpy(w->new_log, w->old_log);
    /* A last line without its newline was torn. If it was ours it comes back. */
    n = (int)strlen(w->new_log);
    if (n && w->new_log[n - 1] != '\n') {
        char *tail = strrchr(w->new_log, '\n');
        tail = tail ? tail + 1 : w->new_log;
        if (*tail >= '0' && *tail <= '9') *tail = 0;
        else if (!append(w->new_log, "\n")) return 0;
    }
    if (!header) {
        sprintf(line, "# M-Film roll log (PowerShot port)%s\nroll = %03d\nfilm = %s\nexposures = %d\nloaded = %s:00\n\n",
                first ? "" : " - continued", (int)roll->number, roll->key, (int)roll->exposures, roll->loaded_at);
        if (!append(w->new_log, line)) return 0;
    }
    int added = 0, ok = 1;
    for (int i = 0; i < roll->exposures; i++) {
        if (w->entries[i].state != GOOD || strcmp(w->entries[i].folder, folder)) continue;
        if (read_receipt(w, roll, i) != 1) return 0;
        frame_line(&w->receipt, line);
        int found = find_frame(w->new_log, line);
        if (found < 0) { out->conflicts++; ok = 0; }
        if (found) continue;
        if (!append(w->new_log, line)) return 0;
        added++;
    }
    if (note && !strstr(w->new_log, note)) {
        sprintf(line, "\n# %s\n", note);
        if (!append(w->new_log, line)) return 0;
    }
    if (exists && !strcmp(w->old_log, w->new_log)) return ok;
    if (!mf_store_write(fresh, w->new_log, (int)strlen(w->new_log)) || !mf_store_remove(path) ||
        !mf_store_rename(fresh, path)) return 0;
    out->added += added;
    return ok;
}

int mf_reconcile(const char *card, const struct mf_roll_id *roll, const char *folder, int checked,
                 const char *note, struct mf_reconciled *out, struct mf_reconcile_work *w)
{
    memset(out, 0, sizeof(*out));
    if (strlen(card) > 8 || (note && strlen(note) > 100) || (folder && strlen(folder) != 8) ||
        !mf_receipt_folder(w->receipts, sizeof(w->receipts), card, roll)) return 0;
    load(w, roll, checked);
    int ok = 1, last = -1;
    for (int i = 0; i < MF_ROLL_RECEIPTS; i++) {
        const struct mf_receipt_entry *e = &w->entries[i];
        if (e->state == ABSENT) continue;
        if (e->state == DUPLICATE) { out->duplicates++; continue; }
        if (e->state == DAMAGED) out->damaged++;
        else {
            out->receipts++;
            out->lost += e->lost;
        }
        if (i >= roll->exposures) { out->extra++; continue; }
        out->shot = i + 1;
        if (e->state != GOOD) continue;
        out->dng[e->dng]++;
        out->jpeg[e->jpeg]++;
        int keep = out->nrecent < MF_RECENT - 1 ? out->nrecent : MF_RECENT - 1;
        for (int k = keep; k > 0; k--) out->recent[k] = out->recent[k - 1];
        out->recent[0].no = i + 1;
        memcpy(out->recent[0].time, e->time, sizeof(e->time));
        memcpy(out->recent[0].fstop, e->fstop, sizeof(e->fstop));
        out->nrecent = keep + 1;
        if (e->folder[0]) last = i;
        else ok = 0;            /* no DCIM-style folder: the darkroom could not list it */
    }
    if (last < 0) return folder ? update_log(card, roll, folder, 1, note, out, w) && ok : ok;
    /* One log per folder, in the order the roll entered them. */
    for (int i = 0, first = 1; i <= last; i++) {
        const struct mf_receipt_entry *e = &w->entries[i];
        if (e->state != GOOD || !e->folder[0]) continue;
        int seen = 0;
        for (int j = 0; j < i && !seen; j++)
            seen = w->entries[j].state == GOOD && !strcmp(w->entries[j].folder, e->folder);
        if (seen) continue;
        const char *line = strcmp(e->folder, w->entries[last].folder) ? 0 : note;
        if (!update_log(card, roll, e->folder, first, line, out, w)) ok = 0;
        first = 0;
    }
    return ok;
}
