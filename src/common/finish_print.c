/* GPL-2.0-or-later. Commit a completed indexed print from its sibling temporary file.
 * Both host and CHDK port file handles are stdio FILE pointers. */
#ifdef CHDK_MODULE_CODE
#include "stdlib.h"
#else
#include <stdio.h>
#endif
#include <string.h>

static int finish_raster(void *stream, const char *temporary, const char *final, int bytes,
                         const char *signature, unsigned length, const char *upper, const char *lower)
{
    FILE *f = stream;
    int complete = ftell(f) == bytes && fflush(f) == 0;
    if (fclose(f) != 0 || !complete) return 0;
    /* Limit publication to the exact sibling created for this print. */
    size_t n = strlen(final);
    if (strncmp(temporary, final, n) || strcmp(temporary + n, ".mft")) return 0;
    const char *ext = strrchr(final, '.');
    if (!ext || (strcmp(ext, upper) && strcmp(ext, lower))) return 0;
    f = fopen(temporary, "rb");
    if (!f) return 0;
    unsigned char head[8];
    complete = length <= sizeof(head) && fread(head, 1, length, f) == length
            && !memcmp(head, signature, length)
            && fseek(f, 0, SEEK_END) == 0 && ftell(f) == bytes;
    if (fclose(f) != 0 || !complete) return 0;
    return rename(temporary, final) == 0;
}

int mf_finish_print(void *stream, const char *temporary, const char *final, int bytes)
{
    return finish_raster(stream, temporary, final, bytes, "BM", 2, ".BMP", ".bmp");
}

int mf_finish_zoom(void *stream, const char *temporary, const char *final, int width, int height)
{
    const char head[8] = {'F','O','Z','1', (char)width, (char)(width >> 8),
                          (char)height, (char)(height >> 8)};
    if (width <= 0 || height <= 0 || width > 65535 || height > 65535 ||
        width > (2147483647 - 16) / height) {
        fclose(stream);
        return 0;
    }
    return finish_raster(stream, temporary, final, 16 + width * height, head, sizeof(head), ".ZOM", ".zom");
}
