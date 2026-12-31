/* GPL-2.0-or-later. Keep incomplete JPEGs outside the gallery namespace. */
#include "jpeg_output.h"
#ifdef CHDK_MODULE_CODE
#include "stdlib.h"
#else
#include <stdio.h>
#include <unistd.h>
#endif
#include <string.h>

static int jpeg_name(const char *path)
{
    const char *ext = strrchr(path, '.');
    if (!ext) return 0;
    char lower[6];
    size_t n = strlen(ext);
    if (n >= sizeof(lower)) return 0;
    for (size_t i = 0; i <= n; i++)
        lower[i] = ext[i] >= 'A' && ext[i] <= 'Z' ? ext[i] + ('a' - 'A') : ext[i];
    return !strcmp(lower, ".jpg") || !strcmp(lower, ".jpeg");
}

int mf_jpeg_pending(const char *final, char *pending, unsigned capacity)
{
    if (!jpeg_name(final)) return 0;
#ifdef CHDK_MODULE_CODE
    /* The module admits one worker. Retry replaces its abandoned temporary. */
    int n = snprintf(pending, capacity, "%s.mjt", final);
#else
    int n = snprintf(pending, capacity, "%s.%ld.mjt", final, (long)getpid());
#endif
    return n > 0 && (unsigned)n < capacity;
}

int mf_jpeg_commit(void *stream, const char *pending, int rows_complete)
{
    FILE *f = stream;
    long length = ftell(f);
    int ok = rows_complete && length >= 4 && fflush(f) == 0;
    if (fclose(f) != 0 || !ok) return 0;
    char final[MF_JPEG_PATH];
    if (strlen(pending) >= sizeof(final)) return 0;
    strcpy(final, pending);
    char *suffix = strrchr(final, '.');
    if (!suffix || strcmp(suffix, ".mjt")) return 0;
    *suffix = 0;
#ifndef CHDK_MODULE_CODE
    suffix = strrchr(final, '.');
    if (!suffix) return 0;
    *suffix = 0;
#endif
    if (!jpeg_name(final)) return 0;
    f = fopen(pending, "rb");
    if (!f) return 0;
    unsigned char marker[2];
    ok = fread(marker, 1, 2, f) == 2 && marker[0] == 0xff && marker[1] == 0xd8 &&
         fseek(f, length - 2, SEEK_SET) == 0 && fread(marker, 1, 2, f) == 2 &&
         marker[0] == 0xff && marker[1] == 0xd9 && ftell(f) == length;
    if (fclose(f) != 0 || !ok) return 0;
    return rename(pending, final) == 0;
}
