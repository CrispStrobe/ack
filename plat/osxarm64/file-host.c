/* Native ABI half of the fixed-signature bridge to Darwin's variadic open. */
#include <fcntl.h>
#include "open-flags.h"

_Static_assert(O_RDONLY == ACK_DARWIN_O_RDONLY && O_WRONLY == ACK_DARWIN_O_WRONLY &&
               O_RDWR == ACK_DARWIN_O_RDWR && O_APPEND == ACK_DARWIN_O_APPEND &&
               O_CREAT == ACK_DARWIN_O_CREAT && O_TRUNC == ACK_DARWIN_O_TRUNC,
               "ACK open flags disagree with Darwin");

int ack_host_open(const char *path, int flags, int mode)
{
    return open(path, flags, (mode_t)mode);
}
