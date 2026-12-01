/* Modern EM open uses an explicit monitor extension; MON 5 remains V7. */
#include <fcntl.h>
#include <stdarg.h>
#include <em_mon.h>

extern int _em_open(const char *, int, int);
#ifdef __emvm
extern int _em_open_legacy(const char *, int);
#endif

int open(const char *path, int flags, ...)
{
    int mode = 0;
#ifdef __emvm
    /* Preserve the compact two-argument MON5 ABI for existing-file opens.
     * Extended flags use MON63 on hosts which implement that contract. */
    if (!(flags & ~EM_O_ACCMODE)) return _em_open_legacy(path, flags);
#endif
    if (flags & O_CREAT) {
        va_list arguments;
        va_start(arguments, flags);
        mode = va_arg(arguments, int);
        va_end(arguments);
    }
    return _em_open(path, flags, mode);
}
