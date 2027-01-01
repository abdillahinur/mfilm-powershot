/* Checked small-file storage for receipts, arming slots and roll logs.
 * Descriptor I/O: Canon's buffered fopen takes a 32 KiB uncached buffer.
 * GPL-2.0-or-later. */
#ifndef MF_STORE_H
#define MF_STORE_H

enum { MF_STORE_ABSENT = -1, MF_STORE_ERROR = -2 };

long mf_store_size(const char *path);           /* bytes, ABSENT for none or a folder */
/* Whole file, at most capacity bytes; ERROR when it is larger or unreadable. */
int mf_store_read(const char *path, void *out, int capacity);
int mf_store_peek(const char *path, void *out, int count);      /* first bytes only */
/* Write, close, read back and compare. Leaves a damaged file on failure. */
int mf_store_write(const char *path, const void *data, int size);
/* Write to pending, verify, then rename to a path that does not exist. */
int mf_store_publish(const char *pending, const char *path, const void *data, int size);
int mf_store_rename(const char *from, const char *to);          /* never replaces */
int mf_store_remove(const char *path);
int mf_store_mkdir(const char *path);

#ifdef MF_STORE_FAULTS
/* Host tests: nonzero fails the numbered operation; the hook may also exit. */
int mf_store_fault(const char *operation, const char *path);
#endif
#endif
