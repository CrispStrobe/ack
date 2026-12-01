/* Fixed Fortran diagnostics need no formatted-I/O buffers or unit table. */
#include <unistd.h>

void f77_message(char *message, long length)
{
    while (length > 0) {
        unsigned count = length > 32767 ? 32767 : (unsigned)length;
        int written = write(2, message, count);
        if (written <= 0) return;
        message += written;
        length -= written;
    }
}
