/* GPL-2.0-or-later. JPEG publication for a single portable developer. */
#ifndef MF_JPEG_OUTPUT_H
#define MF_JPEG_OUTPUT_H
#define MF_JPEG_PATH 192
int mf_jpeg_pending(const char *final, char *pending, unsigned capacity);
int mf_jpeg_commit(void *stream, const char *pending, int rows_complete);
#endif
