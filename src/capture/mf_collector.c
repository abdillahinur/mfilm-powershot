/* GPL-2.0-or-later. */
#include "mf_collector.h"
#include "mf_store.h"
#include "mf_libc.h"

/* Keeps the compiler from moving copies across an index change. There is one
 * core, and the writer and reader are tasks: no hardware barrier is needed. */
#define BARRIER() __asm__ volatile("" ::: "memory")

struct pending {
    struct mf_receipt receipt;
    uint32_t time;
};

static struct pending queue[MF_PENDING];
static int head, count;
static struct mf_roll_id rolls[2];      /* arm() fills the idle one, then switches */
static volatile uint32_t roll_switch;
static uint32_t arm_generation;
static struct mf_capture_status totals;
static int lost_since_receipt, next_sequence, retrying;
static uint32_t retry_at, retry_ms;
static struct mf_roll_id folder_roll;   /* next_sequence belongs to this roll */
static char card_root[8];
static struct mf_roll_id view_roll;     /* the roll frames_used counts */
static int frames_used, frames_known, need_wind;
static struct mf_capture_event event;

static void arm_path(char out[40], uint32_t generation)
{
    sprintf(out, "%s" MF_CAPTURE_ROOT "/ARM%d.DAT", card_root, (int)(generation & 1));
}

void mf_collector_boot(const char *card)
{
    memset(&totals, 0, sizeof(totals));
    memset(rolls, 0, sizeof(rolls));
    memset(&folder_roll, 0, sizeof(folder_roll));
    memset(&view_roll, 0, sizeof(view_roll));
    memset(&event, 0, sizeof(event));
    frames_used = frames_known = need_wind = 0;
    head = count = lost_since_receipt = next_sequence = retrying = 0;
    roll_switch = arm_generation = retry_ms = 0;
    card_root[0] = 0;
    if (strlen(card) >= sizeof(card_root)) return;
    strcpy(card_root, card);
    int found = 0;
    for (uint32_t slot = 0; slot < 2; slot++) {
        char path[40];
        uint8_t bytes[MF_ARM_BYTES];
        struct mf_roll_id roll;
        uint32_t generation;
        arm_path(path, slot);
        int n = mf_store_read(path, bytes, sizeof(bytes));
        if (!mf_arm_decode(&roll, &generation, bytes, n) || (generation & 1) != slot) continue;
        if (found && (int32_t)(generation - arm_generation) < 0) continue;
        rolls[0] = roll;
        arm_generation = generation;
        found = 1;
    }
}

int mf_collector_arm(const struct mf_roll_id *r)
{
    static const struct mf_roll_id none;
    const struct mf_roll_id *active = &rolls[roll_switch & 1];
    struct mf_roll_id empty = none;     /* no film: the options alone */
    if (!r || !r->loaded) {
        if (r) empty.options = r->options;
        r = &empty;
    }
    else if (!mf_roll_valid(r)) return 0;
    uint8_t bytes[MF_ARM_BYTES], saved[MF_ARM_BYTES];
    char path[40];
    arm_path(path, arm_generation);
    if (active->loaded == r->loaded && active->options == r->options &&
        (!r->loaded || mf_receipt_same_roll(active, r))) {
        /* Already in force. Rewrite nothing if the newest slot agrees. */
        struct mf_roll_id on_card;
        uint32_t generation;
        if (mf_arm_decode(&on_card, &generation, saved, mf_store_read(path, saved, sizeof(saved))) &&
            generation == arm_generation && on_card.loaded == r->loaded && on_card.options == r->options &&
            (!r->loaded || mf_receipt_same_roll(&on_card, r))) return 1;
    }
    /* Attribute nothing while the durable choice is uncertain. */
    rolls[(roll_switch + 1) & 1] = none;
    BARRIER();
    roll_switch++;
    BARRIER();
    sprintf(path, "%sML", card_root);
    int ok = mf_store_mkdir(path);
    sprintf(path, "%s" MF_CAPTURE_ROOT, card_root);
    ok = ok && mf_store_mkdir(path) && mf_arm_encode(r, arm_generation + 1, bytes);
    arm_path(path, arm_generation + 1);
    if (!ok || !mf_store_write(path, bytes, sizeof(bytes))) return 0;
    arm_generation++;
    rolls[(roll_switch + 1) & 1] = *r;
    BARRIER();
    roll_switch++;
    return 1;
}

static void current_roll(struct mf_roll_id *out)
{
    uint32_t seen;
    do {
        seen = roll_switch;
        BARRIER();
        *out = rolls[seen & 1];
        BARRIER();
    } while (seen != roll_switch);
}

static int32_t within(int32_t value, int32_t most)
{
    return value < 0 || value > most ? 0 : value;
}

static int copy_text(char *out, int capacity, const char *in)
{
    int n = in ? (int)strlen(in) : 0;
    if (n >= capacity) return 0;
    memset(out, 0, capacity);
    if (n) memcpy(out, in, n);
    return 1;
}

void mf_collector_note(const struct mf_exposure *e)
{
    struct mf_roll_id roll;
    current_roll(&roll);
    if (!roll.loaded) { totals.ignored++; return; }
    if (count == MF_PENDING) { totals.lost++; lost_since_receipt++; return; }
    struct pending *p = &queue[(head + count) % MF_PENDING];
    struct mf_receipt *r = &p->receipt;
    memset(p, 0, sizeof(*p));
    r->roll = roll;
    r->raw = e->raw;
    r->raw_bytes = within(e->raw_bytes, 0x7fffffff);
    r->file_number = within(e->file_number, 9999);
    r->tick = e->tick;
    r->lost = lost_since_receipt;
    r->tv96 = e->tv96;
    r->av96 = e->av96;
    r->fnumber100 = within(e->fnumber100, 9999);
    r->iso = e->iso;
    r->focal = e->focal;
    r->orientation = e->orientation;
    p->time = e->time;
    /* A path that does not fit is not recorded as a different, shorter one. */
    if (r->raw == MF_RAW_SAVED && (!copy_text(r->dng, sizeof(r->dng), e->dng) || !r->dng[0]))
        r->raw = MF_RAW_FAILED;
    copy_text(r->jpeg, sizeof(r->jpeg), e->jpeg);
    lost_since_receipt = 0;
    count++;
}

/* After a boot or a new roll: one file looked for per call, so that the
 * screen and the buttons never wait for a whole folder. */
static void find_frames(void)
{
    struct mf_roll_id roll;
    char folder[40], path[48];
    current_roll(&roll);
    if (!roll.loaded) return;
    if (!view_roll.loaded || !mf_receipt_same_roll(&view_roll, &roll)) {
        view_roll = roll;
        frames_used = frames_known = need_wind = 0;
    }
    if (frames_known) return;
    if (frames_used < MF_ROLL_RECEIPTS && mf_receipt_folder(folder, sizeof(folder), card_root, &roll) &&
        mf_receipt_path(path, sizeof(path), folder, frames_used + 1, "MFR") &&
        mf_store_size(path) >= 0) frames_used++;
    else frames_known = 1;
}

/* Upstream's record_frame(): one beep past the end and no more about that
 * frame, one without a RAW, two for the roll's last frame. */
static void frame_used(const struct mf_receipt *r)
{
    struct mf_roll_id roll;
    current_roll(&roll);
    if (!roll.loaded || !mf_receipt_same_roll(&roll, &r->roll)) return;
    view_roll = roll;
    frames_used = r->sequence;
    frames_known = 1;
    memset(&event, 0, sizeof(event));
    event.frame = r->sequence;
    need_wind = 0;
    if (r->sequence > roll.exposures) { event.past_end = event.beeps = 1; return; }
    if (r->raw != MF_RAW_SAVED) event.no_raw = event.beeps = 1;
    if (r->sequence == roll.exposures) event.beeps += 2;
    need_wind = r->sequence < roll.exposures && !(roll.options & MF_NO_WIND);
}

void mf_collector_view(struct mf_capture_view *out)
{
    struct mf_roll_id roll;
    current_roll(&roll);
    memset(out, 0, sizeof(*out));
    out->options = roll.options;
    if (!roll.loaded) return;
    out->loaded = 1;
    out->roll = roll.number;
    out->exposures = roll.exposures;
    if (!frames_known || !mf_receipt_same_roll(&view_roll, &roll)) return;
    out->known = 1;
    out->taken = frames_used;
    for (int i = 0; i < count; i++)
        if (mf_receipt_same_roll(&queue[(head + i) % MF_PENDING].receipt.roll, &roll)) out->taken++;
    out->finished = out->taken >= roll.exposures;
    out->need_wind = need_wind && !(roll.options & MF_NO_WIND);
}

void mf_collector_wind(void) { need_wind = 0; }

int mf_collector_event(struct mf_capture_event *out)
{
    *out = event;
    memset(&event, 0, sizeof(event));
    return out->frame != 0;
}

enum { RETRY, WRITTEN, DUPLICATE, FULL };

static int write_receipt(struct mf_receipt *r)
{
    char folder[40], path[48], pending[48];
    static uint8_t bytes[MF_RECEIPT_BYTES];     /* spytask only; its stack is 8 KiB */
    static struct mf_receipt old;
    if (!mf_receipt_folder(folder, sizeof(folder), card_root, &r->roll)) return FULL;
    if (!next_sequence || !mf_receipt_same_roll(&folder_roll, &r->roll)) {
        if (!mf_store_mkdir(folder)) return RETRY;
        folder_roll = r->roll;
        next_sequence = 1;
    }
    for (; next_sequence <= MF_ROLL_RECEIPTS; next_sequence++) {
        mf_receipt_path(path, sizeof(path), folder, next_sequence, "MFR");
        int n = mf_store_read(path, bytes, sizeof(bytes));
        if (n == MF_STORE_ABSENT) {
            mf_receipt_path(pending, sizeof(pending), folder, next_sequence, "TMP");
            r->sequence = next_sequence;
            if (!mf_receipt_encode(r, bytes)) {
                /* An unset clock must not cost the exposure its receipt. */
                strcpy(r->taken, "1980-01-01 00:00:00");
                if (!mf_receipt_encode(r, bytes)) return FULL;
            }
            if (!mf_store_publish(pending, path, bytes, sizeof(bytes))) return RETRY;
            next_sequence++;
            return WRITTEN;
        }
        if (!mf_receipt_decode(&old, bytes, n) || !mf_receipt_same_roll(&old.roll, &r->roll)) {
            /* A damaged or foreign file keeps its number and its bytes. */
            totals.collisions++;
            continue;
        }
        /* An earlier attempt may have landed although it looked failed. */
        if (mf_receipt_same_event(&old, r)) {
            next_sequence++;
            return DUPLICATE;
        }
    }
    return FULL;
}

int mf_collector_service(uint32_t now_ms, void (*format)(char out[MF_LOADED_BYTES], uint32_t time))
{
    if (!count) { find_frames(); return 0; }
    if ((retrying && (int32_t)(now_ms - retry_at) < 0)) return count;
    struct pending *p = &queue[head];
    if (!p->receipt.taken[0]) format(p->receipt.taken, p->time);
    int result = write_receipt(&p->receipt);
    if (result == RETRY) {
        totals.failures++;
        retry_ms = !retrying ? 500 : retry_ms < 16000 ? retry_ms * 2 : 16000;
        retry_at = now_ms + retry_ms;
        retrying = 1;
        return count;
    }
    if (result == WRITTEN) { totals.written++; frame_used(&p->receipt); }
    else if (result == DUPLICATE) totals.duplicates++;
    else totals.lost++;
    retrying = 0;
    head = (head + 1) % MF_PENDING;
    return --count;
}

void mf_collector_status(struct mf_capture_status *out)
{
    struct mf_roll_id roll;
    current_roll(&roll);
    *out = totals;
    out->armed = roll.loaded;
    out->roll = roll.number;
    out->pending = count;
}
