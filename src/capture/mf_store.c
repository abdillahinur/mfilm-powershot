/* GPL-2.0-or-later. */
#include "mf_store.h"
#include "mf_libc.h"
#ifndef MF_CHDK
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

#ifdef MF_STORE_FAULTS
#define FAULT(operation, path) mf_store_fault(operation, path)
#else
#define FAULT(operation, path) 0
#endif

long mf_store_size(const char *path)
{
    struct stat st;
    if (stat(path, &st)) return MF_STORE_ABSENT;
#ifdef MF_CHDK
    if (st.st_attrib & DOS_ATTR_DIRECTORY) return MF_STORE_ABSENT;
#else
    if (!S_ISREG(st.st_mode)) return MF_STORE_ABSENT;
#endif
    return (long)st.st_size;
}

static int read_up_to(const char *path, void *out, int count)
{
    int fd = open(path, O_RDONLY, 0777);
    if (fd < 0) return MF_STORE_ERROR;
    int done = 0, n = 1;
    while (done < count && n > 0) {
        n = (int)read(fd, (char *)out + done, count - done);
        if (n > 0) done += n;
    }
    close(fd);
    return n < 0 ? MF_STORE_ERROR : done;
}

int mf_store_read(const char *path, void *out, int capacity)
{
    long size = mf_store_size(path);
    if (size < 0) return MF_STORE_ABSENT;
    if (size > capacity || FAULT("read", path)) return MF_STORE_ERROR;
    return read_up_to(path, out, (int)size) == (int)size ? (int)size : MF_STORE_ERROR;
}

int mf_store_peek(const char *path, void *out, int count)
{
    return mf_store_size(path) < 0 ? MF_STORE_ABSENT : read_up_to(path, out, count);
}

static int matches(const char *path, const void *data, int size)
{
    /* Compared in pieces so that no caller needs a second buffer. */
    char piece[64];
    if (mf_store_size(path) != size || FAULT("verify", path)) return 0;
    int fd = open(path, O_RDONLY, 0777), at = 0;
    if (fd < 0) return 0;
    while (at < size) {
        int want = size - at < (int)sizeof(piece) ? size - at : (int)sizeof(piece);
        int n = (int)read(fd, piece, want);
        if (n <= 0 || memcmp(piece, (const char *)data + at, n)) break;
        at += n;
    }
    close(fd);
    return at == size;
}

int mf_store_write(const char *path, const void *data, int size)
{
    if (FAULT("create", path)) return 0;
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0777);
    if (fd < 0) return 0;
    int request = size;
#ifdef MF_STORE_FAULTS
    if (FAULT("short", path)) request = size / 2;
#endif
    int ok = (int)write(fd, data, request) == size;
#ifndef MF_CHDK
    if (fsync(fd)) ok = 0;
#endif
    /* CHDK's close status is not documented: the read-back decides. */
    if (close(fd) < 0) ok = 0;
    (void)FAULT("written", path);
    return ok && matches(path, data, size);
}

int mf_store_rename(const char *from, const char *to)
{
    if (mf_store_size(to) >= 0 || FAULT("rename", to)) return 0;
    (void)rename(from, to);
    (void)FAULT("renamed", to);
    return mf_store_size(to) >= 0 && mf_store_size(from) < 0;
}

int mf_store_publish(const char *pending, const char *path, const void *data, int size)
{
    return mf_store_size(path) < 0 && mf_store_write(pending, data, size) &&
           mf_store_rename(pending, path) && matches(path, data, size);
}

int mf_store_remove(const char *path)
{
    if (mf_store_size(path) < 0) return 1;
    if (FAULT("remove", path)) return 0;
    (void)remove(path);
    return mf_store_size(path) < 0;
}

int mf_store_mkdir(const char *path)
{
    struct stat st;
    if (stat(path, &st)) {
#ifdef MF_CHDK
        (void)mkdir(path);
#else
        if (mkdir(path, 0777) && errno != EEXIST) return 0;
#endif
        if (stat(path, &st)) return 0;
    }
#ifdef MF_CHDK
    return (st.st_attrib & DOS_ATTR_DIRECTORY) != 0;
#else
    return S_ISDIR(st.st_mode);
#endif
}
