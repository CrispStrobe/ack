#if defined(__i386) || defined(__m68k) || defined(__mips) || defined(__powerpc)
#include <sys/stat.h>
#include "libsys.h"

int
stat(const char* path, struct stat* buf)
{
	return _syscall(__NR_stat, (quad) path, (quad) buf, 0);
}

int
lstat(const char* path, struct stat* buf)
{
	return _syscall(__NR_lstat, (quad) path, (quad) buf, 0);
}

int
fstat(int fd, struct stat* buf)
{
	return _syscall(__NR_fstat, fd, (quad) buf, 0);
}

int
chmod(const char* path, mode_t mode)
{
	return _syscall(__NR_chmod, (quad) path, mode, 0);
}

int
mkdir(const char* path, mode_t mode)
{
	return _syscall(__NR_mkdir, (quad) path, mode, 0);
}

#endif
