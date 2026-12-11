#ifndef ACK_OSXARM64_STDIO_UNISTD_H
#define ACK_OSXARM64_STDIO_UNISTD_H

/* Private to the build of unbuffered flushbuf.c. The platform does not
 * yet provide the rest of the POSIX headers or an ACK-ABI write symbol. */
#include <stddef.h>
extern long w5_darwin_write(int fd, const void *buffer, size_t count);
#define write w5_darwin_write

#endif
