/* GPL-2.0-or-later. Commit a completed indexed print from its sibling temporary file.
 * Both host and CHDK port file handles are stdio FILE pointers. */
#ifdef CHDK_MODULE_CODE
#include "stdlib.h"
#else
#include <stdio.h>
#endif
#include <string.h>

int mf_finish_print(void *stream, const char *temporary, const char *final, int bytes)
{
    FILE *f = stream;
    int complete = ftell(f) == bytes && fflush(f) == 0;
    if (fclose(f) != 0 || !complete) return 0;
    /* Limit publication to the exact sibling created for this print. */
    size_t n = strlen(final);
    if (strncmp(temporary, final, n) || strcmp(temporary + n, ".mft")) return 0;
    const char *ext = strrchr(final, '.');
    if (!ext || (strcmp(ext, ".BMP") && strcmp(ext, ".bmp"))) return 0;
    f = fopen(temporary, "rb");
    if (!f) return 0;
    unsigned char signature[2];
    complete = fread(signature, 1, 2, f) == 2 && signature[0] == 'B' && signature[1] == 'M'
            && fseek(f, 0, SEEK_END) == 0 && ftell(f) == bytes;
    if (fclose(f) != 0 || !complete) return 0;
    return rename(temporary, final) == 0;
}
