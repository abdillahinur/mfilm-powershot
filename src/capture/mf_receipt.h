/* Immutable capture receipts shared by the resident CHDK collector, the
 * companion module and the host. GPL-2.0-or-later. */
#ifndef MF_RECEIPT_H
#define MF_RECEIPT_H
#include <stdint.h>

#define MF_RECEIPT_VERSION 1
#define MF_RECEIPT_BYTES 256
#define MF_ARM_BYTES 96
#define MF_ROLL_RECEIPTS 99     /* per roll folder; two-digit file names */
#define MF_CAPTURE_ROOT "ML/CAPTURE"
#define MF_KEY_BYTES 24
#define MF_LOADED_BYTES 20
#define MF_DNG_PATH 64
#define MF_JPEG_CANDIDATE 48

/* What the collector saw the RAW writer do. SAVED is a claim by the writer:
 * CHDK ignores short writes, so the file still needs validation. */
enum { MF_RAW_OFF, MF_RAW_SAVED, MF_RAW_FAILED, MF_RAW_STATES };

/* Options are about the camera, not the roll: kept in the arming record only.
 * An older record holds zero: count and wind on, PLAY is Canon's, nothing opened at power-on.
 * MF_START_*: FS_STARTUP as it is (0 off, 1 when no film, 2 always). */
enum { MF_HIDE_COUNT = 1, MF_NO_WIND = 2, MF_START_SHIFT = 2, MF_START_MASK = 3, MF_BOOT_NAME = 16, MF_PLAY_PRINTS = 32 };

/* The roll in the camera when the shutter fired. */
struct mf_roll_id {
    int32_t loaded, number, film, exposures;
    char key[MF_KEY_BYTES];
    char loaded_at[MF_LOADED_BYTES];
    int32_t options;
};

struct mf_receipt {
    struct mf_roll_id roll;
    int32_t sequence;           /* 1..99, the exposure's place on its roll */
    int32_t raw;                /* MF_RAW_* */
    int32_t raw_bytes;          /* sensor payload the DNG must at least hold */
    int32_t file_number;
    uint32_t tick;
    int32_t lost;               /* exposures dropped before this one */
    int32_t tv96, av96, fnumber100, iso, focal, orientation;
    char taken[MF_LOADED_BYTES];        /* "2026-12-09 14:03:21" */
    char dng[MF_DNG_PATH];              /* empty unless raw is SAVED */
    char jpeg[MF_JPEG_CANDIDATE];       /* expected name, not an observation */
};

/* Identifies the format, never a memory layout: explicit little-endian. */
int mf_receipt_encode(const struct mf_receipt *r, uint8_t out[MF_RECEIPT_BYTES]);
int mf_receipt_decode(struct mf_receipt *r, const uint8_t *in, int size);
int mf_receipt_same_event(const struct mf_receipt *a, const struct mf_receipt *b);
int mf_receipt_same_roll(const struct mf_roll_id *a, const struct mf_roll_id *b);
int mf_roll_valid(const struct mf_roll_id *r);
uint32_t mf_receipt_hash(const void *data, int size);

/* Two-slot record telling the collector which roll to stamp after a reboot. */
int mf_arm_encode(const struct mf_roll_id *r, uint32_t generation, uint8_t out[MF_ARM_BYTES]);
int mf_arm_decode(struct mf_roll_id *r, uint32_t *generation, const uint8_t *in, int size);

/* "<card>ML/CAPTURE/R012A3F2": the load time separates reused roll numbers. */
int mf_receipt_folder(char *out, int capacity, const char *card, const struct mf_roll_id *r);
int mf_receipt_path(char *out, int capacity, const char *folder, int sequence, const char *ext);
#endif
