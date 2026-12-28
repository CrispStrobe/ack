#ifndef ACK_EM_HOSTIO_H
#define ACK_EM_HOSTIO_H

/* Host services using the stable EM monitor ABI. */
int em_errno(int error);
int em_open(const char *path, int flags, int mode);
int em_read(int fd, char *buffer, int length);
int em_fcntl(int fd, int command, int flags);

#ifdef _WIN32
int em_windows_fd_open(int fd);
#endif

#endif
