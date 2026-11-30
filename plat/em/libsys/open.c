#ifndef __emvm
/* Modern EM open uses an explicit monitor extension; MON 5 remains V7. */
#include <fcntl.h>
#include <stdarg.h>

extern int _em_open(const char *, int, int);

int open(const char *path, int flags, ...)
{
    int mode = 0;
    if (flags & O_CREAT) {
        va_list arguments;
        va_start(arguments, flags);
        mode = va_arg(arguments, int);
        va_end(arguments);
    }
    return _em_open(path, flags, mode);
}
#endif
