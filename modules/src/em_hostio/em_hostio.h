#ifndef ACK_EM_HOSTIO_H
#define ACK_EM_HOSTIO_H

/* Shared POSIX/Emscripten services using the stable EM monitor ABI. */
int em_errno(int error);
int em_open(const char *path, int flags, int mode);
int em_read(int fd, char *buffer, int length);
int em_fcntl(int fd, int command, int flags);

#endif
