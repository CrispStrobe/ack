/* Occam close: only the console channels exist. */
#include <unistd.h>
#include "ocm_chan.h"

void b_close(long index)
{
    if (index < 0 || index >= OCM_FILE_COUNT || !(file[(unsigned)index].f.flgs & C_F_INUSE)) {
        write(2, "CLOSE\n", 6);
        _exit(72);
    }
    file[(unsigned)index].f.flgs = 0;
}
