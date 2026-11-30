/* The two calls the plat tests use (scripts/i51-sweep.py, SDCC side). */
#ifndef SWEEP_UNISTD_H
#define SWEEP_UNISTD_H
int write(int fd, const void* buf, unsigned int n);
int read(int fd, void* buf, unsigned int n);
void _exit(int status);
#endif
