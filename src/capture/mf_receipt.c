/* Versioned receipt codec. GPL-2.0-or-later. */
#include "mf_receipt.h"
#include "mf_libc.h"

/* Same polynomial as state.c, which the resident core does not link. */
uint32_t mf_receipt_hash(const void *data, int n)
{
    const uint8_t *p = data;
    uint32_t c = ~0u;
    while (n-- > 0) {
        c ^= *p++;
        for (int i = 0; i < 8; i++) c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1)));
    }
    return ~c;
}

static void put(uint8_t *p, uint32_t x)
{
    for (int i = 0; i < 4; i++) p[i] = (uint8_t)(x >> (8 * i));
}

static uint32_t get(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

/* Text fields are printable, terminated inside the field and zero padded, so
 * equal records have equal bytes and a log line cannot be forged by one. */
static int text_ok(const char *s, int capacity)
{
    int i = 0;
    while (i < capacity && s[i]) {
        if (s[i] <= ' ' && s[i] != ' ') return 0;
        if (s[i] > '~') return 0;
        i++;
    }
    return i < capacity;
}

static void put_text(uint8_t *out, const char *s, int capacity)
{
    memset(out, 0, capacity);
    memcpy(out, s, strlen(s));
}

static int get_text(char *out, const uint8_t *in, int capacity)
{
    memcpy(out, in, capacity);
    if (!text_ok(out, capacity)) return 0;
    for (int i = (int)strlen(out); i < capacity; i++) if (out[i]) return 0;
    return 1;
}

/* A key is one token in a "film = key" line; a path is one token of a frame line. */
static int token_ok(const char *s, int capacity)
{
    return text_ok(s, capacity) && !strchr(s, ' ');
}

static int date_ok(const char *s, int minutes_only)
{
    const char *shape = minutes_only ? "dddd-dd-dd dd:dd" : "dddd-dd-dd dd:dd:dd";
    for (; *shape; shape++, s++) {
        if (*shape == 'd' ? *s < '0' || *s > '9' : *s != *shape) return 0;
    }
    return !*s;
}

int mf_roll_valid(const struct mf_roll_id *r)
{
    return r->loaded == 1 && r->number >= 1 && r->number <= 999 && r->film >= 0 && r->film < 1000 &&
           (r->exposures == 12 || r->exposures == 24 || r->exposures == 36) &&
           r->key[0] && token_ok(r->key, MF_KEY_BYTES) &&
           text_ok(r->loaded_at, MF_LOADED_BYTES) && date_ok(r->loaded_at, 1);
}

int mf_receipt_same_roll(const struct mf_roll_id *a, const struct mf_roll_id *b)
{
    return a->number == b->number && a->exposures == b->exposures &&
           !strcmp(a->key, b->key) && !strcmp(a->loaded_at, b->loaded_at);
}

int mf_receipt_same_event(const struct mf_receipt *a, const struct mf_receipt *b)
{
    return mf_receipt_same_roll(&a->roll, &b->roll) && a->tick == b->tick &&
           a->raw == b->raw && a->file_number == b->file_number &&
           !strcmp(a->taken, b->taken) && !strcmp(a->dng, b->dng);
}

static int valid(const struct mf_receipt *r)
{
    if (!mf_roll_valid(&r->roll) || r->sequence < 1 || r->sequence > MF_ROLL_RECEIPTS) return 0;
    if (r->raw < 0 || r->raw >= MF_RAW_STATES || r->raw_bytes < 0 || r->lost < 0) return 0;
    if (r->file_number < 0 || r->file_number > 9999 || r->fnumber100 < 0 || r->fnumber100 > 9999) return 0;
    if (!text_ok(r->taken, MF_LOADED_BYTES) || !date_ok(r->taken, 0)) return 0;
    if (!token_ok(r->dng, MF_DNG_PATH) || !token_ok(r->jpeg, MF_JPEG_CANDIDATE)) return 0;
    return (r->raw == MF_RAW_SAVED) == (r->dng[0] != 0);
}

/* magic 4, version 4, size 4, 16 integers, five text fields, zeros, CRC. */
#define INTEGERS 16
#define KEY_AT (12 + 4 * INTEGERS)
#define LOADED_AT (KEY_AT + MF_KEY_BYTES)
#define TAKEN_AT (LOADED_AT + MF_LOADED_BYTES)
#define DNG_AT (TAKEN_AT + MF_LOADED_BYTES)
#define JPEG_AT (DNG_AT + MF_DNG_PATH)
#define RECEIPT_END (JPEG_AT + MF_JPEG_CANDIDATE)
typedef char mf_receipt_fits[RECEIPT_END <= MF_RECEIPT_BYTES - 4 ? 1 : -1];

int mf_receipt_encode(const struct mf_receipt *r, uint8_t out[MF_RECEIPT_BYTES])
{
    if (!valid(r)) return 0;
    memset(out, 0, MF_RECEIPT_BYTES);
    memcpy(out, "MFR1", 4);
    put(out + 4, MF_RECEIPT_VERSION);
    put(out + 8, MF_RECEIPT_BYTES);
    const int32_t values[INTEGERS] = {
        r->roll.number, r->roll.film, r->roll.exposures, r->sequence, r->raw, r->raw_bytes,
        r->file_number, (int32_t)r->tick, r->lost, r->tv96, r->av96, r->fnumber100,
        r->iso, r->focal, r->orientation, r->roll.loaded
    };
    for (int i = 0; i < INTEGERS; i++) put(out + 12 + 4 * i, (uint32_t)values[i]);
    put_text(out + KEY_AT, r->roll.key, MF_KEY_BYTES);
    put_text(out + LOADED_AT, r->roll.loaded_at, MF_LOADED_BYTES);
    put_text(out + TAKEN_AT, r->taken, MF_LOADED_BYTES);
    put_text(out + DNG_AT, r->dng, MF_DNG_PATH);
    put_text(out + JPEG_AT, r->jpeg, MF_JPEG_CANDIDATE);
    put(out + MF_RECEIPT_BYTES - 4, mf_receipt_hash(out, MF_RECEIPT_BYTES - 4));
    return 1;
}

int mf_receipt_decode(struct mf_receipt *r, const uint8_t *in, int size)
{
    if (size != MF_RECEIPT_BYTES || memcmp(in, "MFR1", 4) || get(in + 4) != MF_RECEIPT_VERSION ||
        get(in + 8) != MF_RECEIPT_BYTES ||
        get(in + MF_RECEIPT_BYTES - 4) != mf_receipt_hash(in, MF_RECEIPT_BYTES - 4)) return 0;
    for (int i = RECEIPT_END; i < MF_RECEIPT_BYTES - 4; i++) if (in[i]) return 0;
    memset(r, 0, sizeof(*r));
    int32_t *const fields[INTEGERS] = {
        &r->roll.number, &r->roll.film, &r->roll.exposures, &r->sequence, &r->raw, &r->raw_bytes,
        &r->file_number, (int32_t *)&r->tick, &r->lost, &r->tv96, &r->av96, &r->fnumber100,
        &r->iso, &r->focal, &r->orientation, &r->roll.loaded
    };
    for (int i = 0; i < INTEGERS; i++) *fields[i] = (int32_t)get(in + 12 + 4 * i);
    return get_text(r->roll.key, in + KEY_AT, MF_KEY_BYTES) &&
           get_text(r->roll.loaded_at, in + LOADED_AT, MF_LOADED_BYTES) &&
           get_text(r->taken, in + TAKEN_AT, MF_LOADED_BYTES) &&
           get_text(r->dng, in + DNG_AT, MF_DNG_PATH) &&
           get_text(r->jpeg, in + JPEG_AT, MF_JPEG_CANDIDATE) && valid(r);
}

/* magic 4, version 4, generation 4, loaded, number, film, exposures, texts, options, CRC. */
int mf_arm_encode(const struct mf_roll_id *r, uint32_t generation, uint8_t out[MF_ARM_BYTES])
{
    memset(out, 0, MF_ARM_BYTES);
    memcpy(out, "MFA1", 4);
    put(out + 4, MF_RECEIPT_VERSION);
    put(out + 8, generation);
    if (r->loaded) {
        if (!mf_roll_valid(r)) return 0;
        put(out + 12, 1);
        put(out + 16, (uint32_t)r->number);
        put(out + 20, (uint32_t)r->film);
        put(out + 24, (uint32_t)r->exposures);
        put_text(out + 28, r->key, MF_KEY_BYTES);
        put_text(out + 52, r->loaded_at, MF_LOADED_BYTES);
        put(out + 72, (uint32_t)r->options);
    }
    put(out + MF_ARM_BYTES - 4, mf_receipt_hash(out, MF_ARM_BYTES - 4));
    return 1;
}

int mf_arm_decode(struct mf_roll_id *r, uint32_t *generation, const uint8_t *in, int size)
{
    if (size != MF_ARM_BYTES || memcmp(in, "MFA1", 4) || get(in + 4) != MF_RECEIPT_VERSION ||
        get(in + MF_ARM_BYTES - 4) != mf_receipt_hash(in, MF_ARM_BYTES - 4)) return 0;
    memset(r, 0, sizeof(*r));
    *generation = get(in + 8);
    r->loaded = (int32_t)get(in + 12);
    if (!r->loaded) return 1;
    r->number = (int32_t)get(in + 16);
    r->film = (int32_t)get(in + 20);
    r->exposures = (int32_t)get(in + 24);
    r->options = (int32_t)get(in + 72);
    return get_text(r->key, in + 28, MF_KEY_BYTES) &&
           get_text(r->loaded_at, in + 52, MF_LOADED_BYTES) && mf_roll_valid(r);
}

int mf_receipt_folder(char *out, int capacity, const char *card, const struct mf_roll_id *r)
{
    if (!mf_roll_valid(r) || (int)(strlen(card) + sizeof(MF_CAPTURE_ROOT) + 9) > capacity) return 0;
    uint32_t tag = mf_receipt_hash(r->loaded_at, (int)strlen(r->loaded_at)) & 0xffff;
    sprintf(out, "%s" MF_CAPTURE_ROOT "/R%03d%04X", card, (int)r->number, (unsigned)tag);
    return 1;
}

int mf_receipt_path(char *out, int capacity, const char *folder, int sequence, const char *ext)
{
    if (sequence < 1 || sequence > MF_ROLL_RECEIPTS || (int)(strlen(folder) + strlen(ext) + 5) > capacity) return 0;
    sprintf(out, "%s/%02d.%s", folder, sequence, ext);
    return 1;
}
