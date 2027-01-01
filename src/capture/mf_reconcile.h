/* Turn receipts into the original roll log and exposure count. The receipts
 * are the record: running this again, or after any interruption, converges on
 * the same logs. GPL-2.0-or-later. */
#ifndef MF_RECONCILE_H
#define MF_RECONCILE_H
#include "mf_receipt.h"

#define MF_LOG_BYTES 4095       /* 36 frames and their headers stay below 3 KiB */
#define MF_RECENT 5

/* Observed when reconciled, never stored: a late file changes the answer. */
enum { MF_FILE_UNCHECKED, MF_FILE_NONE, MF_FILE_MISSING, MF_FILE_BAD, MF_FILE_SHARED, MF_FILE_PRESENT };

struct mf_reconciled {
    int shot;                   /* exposures used, at most the roll's length */
    int receipts, damaged, duplicates;
    int extra;                  /* shot after the end of the roll: kept, not logged */
    int lost;                   /* dropped by the collector, as later receipts tell */
    int added;                  /* frame lines this run put in the logs */
    int conflicts;              /* log entries left alone because they disagree */
    int dng[MF_FILE_PRESENT + 1], jpeg[MF_FILE_PRESENT + 1];    /* frames in each state */
    int nrecent;                /* newest first */
    struct { int no; char time[6], fstop[6]; } recent[MF_RECENT];
};

/* About 12 KiB: the film OS may hold most of the heap while a roll is rewound.
 * Paths are compared by CRC-32 within one roll; lines come from the receipts. */
struct mf_reconcile_work {
    struct mf_receipt_entry {
        uint32_t event, dng_name, jpeg_name;
        int lost;
        char folder[9], time[6], fstop[6];
        uint8_t state, dng, jpeg;
    } entries[MF_ROLL_RECEIPTS];
    struct mf_receipt receipt;
    char receipts[40];
    char old_log[MF_LOG_BYTES + 1], new_log[MF_LOG_BYTES + 1];
};

/* card "A/"; folder: the DCIM folder Canon is using ("101___12"), for the log
 * of a roll without exposures. File states are read for frames after
 * checked; note (or NULL) is a comment line for the newest log. 1 when every
 * log on the card agrees with the receipts. */
int mf_reconcile(const char *card, const struct mf_roll_id *roll, const char *folder, int checked,
                 const char *note, struct mf_reconciled *out, struct mf_reconcile_work *w);
#endif
