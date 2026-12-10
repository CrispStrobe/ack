/* Occam exit. */
#include <unistd.h>

void b_exit(long status)
{
    _exit((int)status);
}
