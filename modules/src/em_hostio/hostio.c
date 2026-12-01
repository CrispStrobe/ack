/* Translate host services to the EM ABI, including hosts with non-V7 errno. */
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include "em_mon.h"
#include "em_hostio.h"

int em_errno(int error)
{
    /* The target errno.h numbers are part of the EM ABI, not the host ABI. */
    if (error == EPERM) return 1;
    if (error == ENOENT) return 2;
    if (error == ESRCH) return 3;
    if (error == EINTR) return 4;
    if (error == EIO) return 5;
    if (error == ENXIO) return 6;
    if (error == E2BIG) return 7;
    if (error == ENOEXEC) return 8;
    if (error == EBADF) return 9;
    if (error == ECHILD) return 10;
    if (error == EAGAIN) return 11;
#ifdef EWOULDBLOCK
    if (error == EWOULDBLOCK) return 11;
#endif
    if (error == ENOMEM) return 12;
    if (error == EACCES) return 13;
    if (error == EFAULT) return 14;
#ifdef ENOTBLK
    if (error == ENOTBLK) return 15;
#endif
    if (error == EBUSY) return 16;
    if (error == EEXIST) return 17;
    if (error == EXDEV) return 18;
    if (error == ENODEV) return 19;
    if (error == ENOTDIR) return 20;
    if (error == EISDIR) return 21;
    if (error == EINVAL) return 22;
    if (error == ENFILE) return 23;
    if (error == EMFILE) return 24;
    if (error == ENOTTY) return 25;
#ifdef ETXTBSY
    if (error == ETXTBSY) return 26;
#endif
    if (error == EFBIG) return 27;
    if (error == ENOSPC) return 28;
    if (error == ESPIPE) return 29;
    if (error == EROFS) return 30;
    if (error == EMLINK) return 31;
    if (error == EPIPE) return 32;
    if (error == EDOM) return 33;
    if (error == ERANGE) return 34;
    if (error == EILSEQ) return 88;
    return 5; /* An error without an EM equivalent remains an I/O failure. */
}

int em_open(const char *path, int flags, int mode)
{
    int host;
    if ((flags & EM_O_ACCMODE) == EM_O_ACCMODE
            || (flags & ~(EM_O_ACCMODE | EM_O_CREAT | EM_O_EXCL | EM_O_TRUNC
                          | EM_O_APPEND | EM_O_NONBLOCK))) {
        errno = EINVAL;
        return -1;
    }
    switch (flags & EM_O_ACCMODE) {
        case 0: host = O_RDONLY; break;
        case 1: host = O_WRONLY; break;
        default: host = O_RDWR; break;
    }
    if (flags & EM_O_CREAT) host |= O_CREAT;
    if (flags & EM_O_EXCL) host |= O_EXCL;
    if (flags & EM_O_TRUNC) host |= O_TRUNC;
    if (flags & EM_O_APPEND) host |= O_APPEND;
    if (flags & EM_O_NONBLOCK) host |= O_NONBLOCK;
    return open(path, host, mode);
}

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
/* Emscripten 4.0.23's F_SETFL only ORs flags. Updating the shared open-file
 * description directly implements both setting and clearing these flags. */
EM_JS(int, em_set_host_flags, (int fd, int flags, int badfd), {
    var stream = FS.getStream(fd);
    if (!stream) return -badfd;
    stream.flags = flags;
    return 0;
});
/* PIPEFS reports EAGAIN for an empty pipe even after its last writer
 * closes. Inspect the actual shared pipe and all live (including dup) ends
 * before translating that specific result into EOF. */
EM_JS(int, em_pipe_eof, (int fd), {
    var stream = FS.getStream(fd);
    if (!stream || !stream.node || !stream.node.pipe) return 0;
    var pipe = stream.node.pipe;
    for (var bucket of pipe.buckets)
        if (bucket.offset !== bucket.roffset) return 0;
    for (var other of FS.streams)
        if (other && other.node && other.node.pipe === pipe && other.isWrite) return 0;
    return 1;
});
#endif

int em_read(int fd, char *buffer, int length)
{
    int result = read(fd, buffer, length);
#ifdef __EMSCRIPTEN__
    if (result == -1 && errno == EAGAIN && em_pipe_eof(fd)) return 0;
#endif
    return result;
}

int em_fcntl(int fd, int command, int flags)
{
    int original, result;
    if (command != EM_F_GETFL && command != EM_F_SETFL) {
        errno = EINVAL;
        return -1;
    }
    original = fcntl(fd, F_GETFL);
    if (original == -1) return -1;
    if (command == EM_F_GETFL) {
        result = original & O_ACCMODE;
        if (original & O_NONBLOCK) result |= EM_O_NONBLOCK;
        if (original & O_APPEND) result |= EM_O_APPEND;
        return result;
    }
    if (flags & ~(EM_O_ACCMODE | EM_O_NONBLOCK | EM_O_APPEND)) {
        errno = EINVAL;
        return -1;
    }
    result = original & ~(O_NONBLOCK | O_APPEND);
    if (flags & EM_O_NONBLOCK) result |= O_NONBLOCK;
    if (flags & EM_O_APPEND) result |= O_APPEND;
#ifdef __EMSCRIPTEN__
    result = em_set_host_flags(fd, result, EBADF);
    if (result < 0) { errno = -result; return -1; }
    return result;
#else
    return fcntl(fd, F_SETFL, result);
#endif
}

