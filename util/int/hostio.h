#ifndef EM_INT_HOSTIO_H
#define EM_INT_HOSTIO_H

int em_errno(int error);
int em_open(const char *path, int flags, int mode);
int em_read(int fd, char *buffer, int length);
int em_fcntl(int fd, int command, int flags);
int em_termios(int fd, int request, ptr address);

#endif
