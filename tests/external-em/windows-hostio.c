#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <io.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "global.h"
#include "hostio.h"
#include "em_mon.h"

#ifdef __MINGW32__
/* MinGW-w64 exports this UCRT function but omits its declaration. */
__declspec(dllimport) _invalid_parameter_handler __cdecl
_set_thread_local_invalid_parameter_handler(_invalid_parameter_handler handler);
#endif

static int original_handler_calls;

static void handler(const wchar_t* expression, const wchar_t* function,
                    const wchar_t* file, unsigned int line, uintptr_t reserved)
{
    (void)expression;
    (void)function;
    (void)file;
    (void)line;
    (void)reserved;
    ++original_handler_calls;
}

int main(void)
{
    const char* path = "ack-monitor.bin";
    const char bytes[] = {0, 13, 10, 26, 10};
    char output[sizeof bytes];
    int fd;
    _invalid_parameter_handler previous = _set_thread_local_invalid_parameter_handler(handler);

    fd = em_open(path, 1 | EM_O_CREAT | EM_O_EXCL, 0666);
    assert(fd >= 0);
    assert(em_open(path, 1 | EM_O_CREAT | EM_O_EXCL, 0666) == -1 && errno == EEXIST);
    assert(_write(fd, bytes, 4) == 4);
    assert(_close(fd) == 0);

    fd = em_open(path, 1 | EM_O_APPEND, 0);
    assert(fd >= 0);
    assert(_write(fd, bytes + 4, 1) == 1);
    assert(_close(fd) == 0);

    fd = em_open(path, 0, 0);
    assert(fd >= 0);
    assert(em_read(fd, output, -1) == -1 && errno == EINVAL);
    assert(em_read(fd, output, sizeof output) == sizeof output);
    assert(memcmp(output, bytes, sizeof output) == 0);
    assert(em_read(fd, output, 1) == 0);
    assert(em_fcntl(fd, EM_F_GETFL, 0) == -1 && em_errno(errno) == 22);
    assert(em_fcntl(fd, EM_F_SETFL, EM_O_APPEND) == -1 && em_errno(errno) == 22);
    assert(em_termios(fd, EM_TIOCGETP, 0) == -1 && em_errno(errno) == 25);
    assert(em_termios(fd, EM_TIOCSETP, 0) == -1 && em_errno(errno) == 25);
    assert(em_termios(fd, EM_TIOCSETN, 0) == -1 && em_errno(errno) == 25);
    assert(em_termios(fd, 0, 0) == -1 && em_errno(errno) == 22);
    assert(_close(fd) == 0);
    assert(!em_windows_fd_open(fd) && errno == EBADF);
    assert(em_read(fd, output, 1) == -1 && errno == EBADF);

    assert(em_open(path, EM_O_NONBLOCK, 0) == -1 && errno == EINVAL);
    assert(em_read(INT_MAX, output, 1) == -1 && errno == EBADF);
    assert(_set_thread_local_invalid_parameter_handler(previous) == handler);
    assert(original_handler_calls == 0);
    assert(_unlink(path) == 0);
    puts("Windows PE blocking file, EOF, invalid descriptor and monitor refusal controls passed");
    return 0;
}
