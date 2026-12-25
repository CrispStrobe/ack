/* Real host services for the compact integer interpreter. Each target file
 * descriptor owns a host descriptor; closing a VM stream cannot close the
 * embedding process's standard streams. No host PID escapes into the VM. */
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/timeb.h>
#include <unistd.h>
#include "em_mon.h"
#include "em_hostio.h"
#include "emvm.h"
#include "emvm_hostio.h"

#define FD_COUNT 64 /* The historical dup2 ABI reserves bit 6 of its first fd. */
struct descriptor {
    int host;
    unsigned char console, trace_output;
};
static struct descriptor descriptors[FD_COUNT];
static int trace_output;

static uint16_t get16(const uint8_t *p)
{
    return p[0] | ((uint16_t)p[1] << 8);
}

static void put16(uint8_t *p, uint16_t n)
{
    p[0] = (uint8_t)n;
    p[1] = (uint8_t)(n >> 8);
}

static void push(uint8_t *memory, uint16_t *sp, uint16_t n)
{
    *sp -= 2;
    put16(memory + *sp, n);
}

static void error_result(uint8_t *memory, uint16_t *sp, int error)
{
    int number = em_errno(error);
    push(memory, sp, number);
    push(memory, sp, number);
}

static void word_result(uint8_t *memory, uint16_t *sp, int value)
{
    if (value < 0) error_result(memory, sp, errno);
    else {
        push(memory, sp, value);
        push(memory, sp, 0);
    }
}

static void void_result(uint8_t *memory, uint16_t *sp, int value)
{
    if (value < 0) error_result(memory, sp, errno);
    else push(memory, sp, 0);
}

static int host_fd(uint16_t fd)
{
    if (fd >= FD_COUNT || descriptors[fd].host < 0) {
        errno = EBADF;
        return -1;
    }
    return descriptors[fd].host;
}

static int new_fd(int host, int console, int trace)
{
    int fd;
    if (host < 0) return -1;
    for (fd = 0; fd < FD_COUNT; ++fd) {
        if (descriptors[fd].host < 0) {
            descriptors[fd].host = host;
            descriptors[fd].console = console;
            descriptors[fd].trace_output = trace;
            return fd;
        }
    }
    close(host);
    errno = EMFILE;
    return -1;
}

void emvm_host_begin(int trace)
{
    int fd;
    trace_output = trace;
    for (fd = 0; fd < FD_COUNT; ++fd) descriptors[fd].host = -1;
    for (fd = 0; fd < 3; ++fd) {
        descriptors[fd].host = dup(fd);
        descriptors[fd].console = 1;
        descriptors[fd].trace_output = fd != 0;
    }
}

void emvm_host_end(void)
{
    int fd;
    for (fd = 0; fd < FD_COUNT; ++fd) {
        if (descriptors[fd].host >= 0) close(descriptors[fd].host);
        descriptors[fd].host = -1;
    }
}

static int memory_range(uint16_t address, uint16_t length, uint16_t size)
{
    if ((uint32_t)address + length > size) {
        errno = EFAULT;
        return 0;
    }
    return 1;
}

static const char *path_string(uint8_t *memory, uint16_t address, uint16_t size)
{
    if (address >= size || !memchr(memory + address, 0, size - address)) {
        errno = EFAULT;
        return NULL;
    }
    return (const char *)memory + address;
}

static int own_signal(int pid, int sig)
{
    int native;
    if (pid != 0 && pid != 1) { errno = ESRCH; return -1; }
    switch (sig) {
    case 0: return 0;
    case 1: native = SIGHUP; break;
    case 2: native = SIGINT; break;
    case 3: native = SIGQUIT; break;
    case 4: native = SIGILL; break;
    case 5: native = SIGTRAP; break;
    case 6: native = SIGABRT; break;
#ifdef SIGEMT
    case 7: native = SIGEMT; break;
#endif
    case 8: native = SIGFPE; break;
    case 9: native = SIGKILL; break;
    case 10: native = SIGBUS; break;
    case 11: native = SIGSEGV; break;
    case 12: native = SIGSYS; break;
    case 13: native = SIGPIPE; break;
    case 14: native = SIGALRM; break;
    case 15: native = SIGTERM; break;
    default: errno = EINVAL; return -1;
    }
    fflush(NULL);
    return raise(native);
}

int emvm_host_monitor(uint16_t call, uint8_t *memory, uint16_t memory_size,
                      uint16_t *sp)
{
    int words, returns = 4, fd, result, flags, i, first, second;
    uint16_t a = 0, b = 0, c = 0, d = 0;
    uint32_t end;
    int32_t offset;
    off_t position, original;
    const char *path;
    int pipe_ends[2];
    struct timeb now;

    switch (call) {
    case 3: case 4: case 54: case EM_MON_FCNTL: case EM_MON_OPEN:
        words = 3; break;
    case 5: case 8: case 37: case 41: case 48:
        words = 2; break;
    case 6: case 10: case 35: case 60:
        words = 1; break;
    case 19:
        words = 4; returns = 6; break;
    case 42:
        words = 0; returns = 6; break;
    default: return 0;
    }
    end = (uint32_t)*sp + 2 * words;
    if ((*sp & 1) || end > memory_size || end < (uint32_t)returns) return -1;
    if (words > 0) a = get16(memory + *sp);
    if (words > 1) b = get16(memory + *sp + 2);
    if (words > 2) c = get16(memory + *sp + 4);
    if (words > 3) d = get16(memory + *sp + 6);
    *sp = (uint16_t)end;

    switch (call) {
    case 3: case 4:
        fd = host_fd(a);
        if (fd < 0 || !memory_range(b, c, memory_size)) result = -1;
        else if (c > INT16_MAX) { errno = EINVAL; result = -1; }
        else if (call == 3) result = em_read(fd, (char *)memory + b, c);
        else if (trace_output && descriptors[a].trace_output) {
            for (i = 0; i < c; ++i) em_putc(memory[b + i]);
            result = c;
        } else result = write(fd, memory + b, c);
        word_result(memory, sp, result);
        break;

    case 5: case 8: case EM_MON_OPEN:
        path = path_string(memory, a, memory_size);
        flags = b;
        if (!path) result = -1;
        else if (call == 5 && ((flags & ~EM_O_ACCMODE) || flags == EM_O_ACCMODE)) {
            errno = EINVAL;
            result = -1;
        } else {
            if (call == 8) {
                c = b;
                flags = 1 | EM_O_CREAT | EM_O_TRUNC;
            }
            result = new_fd(em_open(path, flags, c), 0, 0);
        }
        word_result(memory, sp, result);
        break;

    case 6:
        fd = host_fd(a);
        result = fd < 0 ? -1 : close(fd);
        if (result == 0) descriptors[a].host = -1;
        void_result(memory, sp, result);
        break;

    case 10:
        path = path_string(memory, a, memory_size);
        void_result(memory, sp, path ? unlink(path) : -1);
        break;

    case 19:
        fd = host_fd(a);
        offset = (int32_t)((uint32_t)b | ((uint32_t)c << 16));
        position = -1;
        if (fd >= 0) {
            if (descriptors[a].console) errno = ESPIPE;
            else {
                original = lseek(fd, 0, SEEK_CUR);
                position = lseek(fd, offset, (int16_t)d);
                if (position > INT32_MAX || position < INT32_MIN) {
                    if (original >= 0) lseek(fd, original, SEEK_SET);
                    errno = EFBIG;
                    position = -1;
                }
            }
        }
        if (position < 0) error_result(memory, sp, errno);
        else {
            push(memory, sp, (uint32_t)position >> 16);
            push(memory, sp, (uint16_t)position);
            push(memory, sp, 0);
        }
        break;

    case 37:
        void_result(memory, sp, own_signal((int16_t)a, (int16_t)b));
        break;

    case 35:
        if (!memory_range(a, 10, memory_size)) result = -1;
        else if (ftime(&now) < 0) result = -1;
        else if (now.time < INT32_MIN || now.time > INT32_MAX) {
            errno = ERANGE;
            result = -1;
        } else {
            put16(memory + a, (uint32_t)now.time);
            put16(memory + a + 2, (uint32_t)now.time >> 16);
            put16(memory + a + 4, now.millitm);
            put16(memory + a + 6, now.timezone);
            put16(memory + a + 8, now.dstflag);
            result = 0;
        }
        void_result(memory, sp, result);
        break;

    case 41:
        fd = host_fd(a & 63);
        if (a > 127 || fd < 0 || ((a & 64) && b >= FD_COUNT)) {
            errno = EBADF;
            result = -1;
        } else if (a & 64) {
            if ((a & 63) == b) result = b;
            else {
                result = dup(fd);
                if (result >= 0) {
                    if (descriptors[b].host >= 0) close(descriptors[b].host);
                    descriptors[b] = descriptors[a & 63];
                    descriptors[b].host = result;
                    result = b;
                }
            }
        } else result = new_fd(dup(fd), descriptors[a].console, descriptors[a].trace_output);
        word_result(memory, sp, result);
        break;

    case 42:
        first = -1; second = -1;
        for (i = 0; i < FD_COUNT; ++i) if (descriptors[i].host < 0) {
            if (first < 0) first = i;
            else { second = i; break; }
        }
        if (second < 0) { errno = EMFILE; result = -1; }
        else result = pipe(pipe_ends);
        if (result < 0) error_result(memory, sp, errno);
        else {
            first = new_fd(pipe_ends[0], 0, 0);
            second = new_fd(pipe_ends[1], 0, 0);
            push(memory, sp, first);
            push(memory, sp, second);
            push(memory, sp, 0);
        }
        break;

    case 48:
        /* This profile has no host-signal to EM-trap dispatcher. */
        error_result(memory, sp, EINVAL);
        break;

    case 54:
        fd = host_fd(a);
        result = (fd < 0 || !memory_range(c, 6, memory_size)) ? -1
            : emvm_host_ioctl(fd, b, memory + c);
        void_result(memory, sp, result);
        break;

    case 60:
        push(memory, sp, umask(a));
        break;

    case EM_MON_FCNTL:
        fd = host_fd(a);
        word_result(memory, sp, fd < 0 ? -1 : em_fcntl(fd, b, c));
        break;
    }
    return 1;
}
