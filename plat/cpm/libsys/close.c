#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include <string.h>
#include <cpm.h>
#include "cpmsys.h"

int close(int fd)
{
    struct FCBE* fcbe;
    int result = 0;
    uint8_t olduser;

    __init_file_descriptors();
    if ((fd < 0) || (fd >= NUM_FILE_DESCRIPTORS)
        || !__fd[fd].fcb.f[0])
    {
        errno = EBADF;
        return -1;
    }

    fcbe = &__fd[fd];
    if (fcbe->fcb.dr != 0)
    {
        /* Drive zero is the console, including the initial stdin/stdout/stderr
         * descriptors. Their reserved name byte does not name a disk file. */

        olduser = cpm_get_user();
        cpm_set_user(fcbe->user);
        if (cpm_close_file(&fcbe->fcb) == 0xff)
        {
            errno = EIO;
            result = -1;
        }
        cpm_set_user(olduser);
    }

    memset(fcbe, 0, sizeof(struct FCBE));
    return result;
}

