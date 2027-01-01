/* Companion side of the resident capture experiment. GPL-2.0-or-later. */
#ifndef MF_MODULE_CAPTURE_H
#define MF_MODULE_CAPTURE_H
#include "runtime.h"

/* After the state slots are read: bring the roll up to date with the
 * exposures made while this module was not loaded, then arm the collector.
 * 1 when state changed and should be saved. */
int mf_capture_resume(struct mf_state *s);
/* Roll actions; 0 leaves s as it was. save() stores s and returns 1. */
int mf_capture_load(struct mf_state *s, int film, int exposures, int (*save)(void));
/* After a change to a setting the core keeps. */
void mf_capture_settings(const struct mf_state *s);
void mf_capture_reapply(const struct mf_state *s);
int mf_capture_rewind(struct mf_state *s, int (*save)(void));
/* The roll reached its end since the last launch. */
extern int mf_capture_roll_ended;
/* FOS_OPEN_*: what the core asked for, or the shelf. */
extern int mf_capture_opening;
#endif
