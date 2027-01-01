/* Calls added to the staged CHDK core. GPL-2.0-or-later. */
#ifndef MF_CAPTURE_CHDK_H
#define MF_CAPTURE_CHDK_H
#include "mf_receipt.h"
void mf_capture_boot(void);             /* spytask, once the card is usable */
void mf_capture_begin(void);            /* RAW hook: before EXIF capture clears the shutter time */
/* RAW hook: path is raw.c's file name, valid only when raw is SAVED */
void mf_capture_note(int raw, const char *path);
void mf_capture_service(void);          /* spytask, hook released */
void mf_capture_draw(void);             /* spytask, after gui_redraw() */
int mf_capture_key(void);               /* keyboard task: 1 hides the buttons from Canon */
#endif
