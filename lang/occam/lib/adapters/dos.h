#ifndef OCCAM_DOS_H
#define OCCAM_DOS_H

/* Checked INT 21h handle services; -1 always means a reported DOS error. */
int ocm_dos_getinfo(int fd);
int ocm_dos_setinfo(int fd, int info);
int ocm_dos_ready(int fd);
/* ACK's DOS libc extension is not declared by the generic fcntl header. */
int _setmode(int fd, int mode);

#endif
