#include <errno.h>
#include <fcntl.h>
#include <em_mon.h>
#include <stdarg.h>

extern int _em_fcntl(int, int, int);

int fcntl(int fd, int command, ...)
{
    int flags = 0;
    if (command == EM_F_SETFL) {
        va_list arguments;
        va_start(arguments, command);
        flags = va_arg(arguments, int);
        va_end(arguments);
    } else if (command != EM_F_GETFL) {
        errno = EINVAL;
        return -1;
    }
    return _em_fcntl(fd, command, flags);
}
