#ifndef ACK_OSXARM64_STDIO_UNISTD_H
#define ACK_OSXARM64_STDIO_UNISTD_H

/* Private to the stdio build. These are not public POSIX interfaces. */
#include <stddef.h>
extern long ack_darwin_read(int fd, void *buffer, size_t count);
extern long w5_darwin_write(int fd, const void *buffer, size_t count);
extern int ack_darwin_open(const char *path, int flags, int mode);
extern int ack_darwin_close(int fd);
extern long ack_darwin_lseek(int fd, long offset, int whence);
#define read ack_darwin_read
#define write w5_darwin_write
#define open ack_darwin_open
#define close ack_darwin_close
#define lseek ack_darwin_lseek
extern void ack_darwin_exit(int status);
#define _exit ack_darwin_exit

#endif
