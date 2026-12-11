#ifndef ACK_OSXARM64_STDIO_UNISTD_H
#define ACK_OSXARM64_STDIO_UNISTD_H

/* Private to the build of unbuffered fillbuf.c and flushbuf.c. The platform
 * does not yet provide public ACK-ABI read/write or the POSIX headers. */
#include <stddef.h>
extern long ack_darwin_read(int fd, void *buffer, size_t count);
extern long w5_darwin_write(int fd, const void *buffer, size_t count);
#define read ack_darwin_read
#define write w5_darwin_write

#endif
