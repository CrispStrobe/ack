/* Translate host services to the EM ABI, including hosts with non-V7 errno. */
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include "em_mon.h"
#include "global.h"
#include "hostio.h"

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


#include "mem.h"
#include "monstruct.h"
#include "whatever.h"

#ifndef __EMSCRIPTEN__
#include <termios.h>

/* sgtty's speed indices are an EM ABI, never host speed_t values. */
static const speed_t em_speeds[] = {
    B0, B50, B75, B110, B134, B150, B200, B300,
    B600, B1200, B1800, B2400, B4800, B9600, B19200, B38400
};

static int em_speed(speed_t speed)
{
    int i;
    for (i = 0; i < 16; ++i)
        if (em_speeds[i] == speed) return i;
    errno = EINVAL;
    return -1;
}
#endif

/* Native implementations translate the supported V7 sgtty fields to POSIX
 * termios. Unknown sgtty modes fail rather than being silently ignored.
 * Emscripten's default TTY.tcsets is a successful no-op; it is deliberately
 * not used to pretend that an in-browser terminal changed its mode. */
int em_termios(int fd, int request, ptr address)
{
#ifndef __EMSCRIPTEN__
    struct termios tty;
    int ispeed, ospeed, flags;
    enum { EM_CBREAK = 2, EM_ECHO = 8, EM_CRMOD = 16, EM_RAW = 32,
           EM_ODDP = 64, EM_EVENP = 128 };
#endif
    if (request != EM_TIOCGETP && request != EM_TIOCSETP && request != EM_TIOCSETN) {
        errno = EINVAL;
        return -1;
    }
#ifdef __EMSCRIPTEN__
    errno = ENOTTY;
    return -1;
#else
    if (tcgetattr(fd, &tty) == -1) return -1;
    if (memfault(address, V7sg_sz)) return -1;
    if (request == EM_TIOCGETP) {
        ispeed = em_speed(cfgetispeed(&tty));
        ospeed = em_speed(cfgetospeed(&tty));
        if (ispeed < 0 || ospeed < 0) return -1;
        flags = 0;
        if (!(tty.c_lflag & ICANON))
            flags |= (tty.c_lflag & ISIG) ? EM_CBREAK : EM_RAW;
        if (tty.c_lflag & ECHO) flags |= EM_ECHO;
        if ((tty.c_iflag & ICRNL) && (tty.c_oflag & OPOST)
                && (tty.c_oflag & ONLCR)) flags |= EM_CRMOD;
        if (!(tty.c_cflag & PARENB)) flags |= EM_ODDP | EM_EVENP;
        else flags |= (tty.c_cflag & PARODD) ? EM_ODDP : EM_EVENP;
        mem_stn(address, ispeed, 1);
        mem_stn(address + 1, ospeed, 1);
        mem_stn(address + 2, tty.c_cc[VERASE], 1);
        mem_stn(address + 3, tty.c_cc[VKILL], 1);
        mem_stn(address + 4, flags, 2);
        return 0;
    }
    ispeed = mem_ldu(address, 1);
    ospeed = mem_ldu(address + 1, 1);
    flags = mem_ldu(address + 4, 2);
    if (ispeed >= 16 || ospeed >= 16
            || (flags & ~(EM_CBREAK | EM_ECHO | EM_CRMOD | EM_RAW | EM_ODDP | EM_EVENP))) {
        errno = EINVAL;
        return -1;
    }
    if (cfsetispeed(&tty, em_speeds[ispeed]) == -1
            || cfsetospeed(&tty, em_speeds[ospeed]) == -1) return -1;
    tty.c_cc[VERASE] = mem_ldu(address + 2, 1);
    tty.c_cc[VKILL] = mem_ldu(address + 3, 1);
    if (flags & EM_RAW) {
        tty.c_iflag &= ~(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR | ICRNL | IXON);
        tty.c_oflag &= ~OPOST;
        tty.c_lflag &= ~(ECHO | ECHONL | ICANON | ISIG | IEXTEN);
        tty.c_cflag &= ~(CSIZE | PARENB);
        tty.c_cflag |= CS8;
    } else {
        tty.c_lflag |= ISIG;
        if (flags & EM_CBREAK) tty.c_lflag &= ~ICANON;
        else tty.c_lflag |= ICANON;
        if (flags & EM_ECHO) tty.c_lflag |= ECHO;
        else tty.c_lflag &= ~ECHO;
        if (flags & EM_CRMOD) {
            tty.c_iflag |= ICRNL;
            tty.c_oflag |= OPOST | ONLCR;
        } else {
            tty.c_iflag &= ~ICRNL;
            tty.c_oflag &= ~ONLCR;
        }
        if ((flags & (EM_ODDP | EM_EVENP)) == EM_ODDP) {
            tty.c_cflag |= PARENB | PARODD;
        } else if ((flags & (EM_ODDP | EM_EVENP)) == EM_EVENP) {
            tty.c_cflag |= PARENB;
            tty.c_cflag &= ~PARODD;
        } else {
            tty.c_cflag &= ~PARENB;
        }
    }
    if (flags & (EM_CBREAK | EM_RAW)) {
        tty.c_cc[VMIN] = 1;
        tty.c_cc[VTIME] = 0;
    }
    return tcsetattr(fd, request == EM_TIOCSETP ? TCSAFLUSH : TCSANOW, &tty);
#endif
}
