/*
 * System call layer for plat/eater65c02: a one-way console.
 *
 * Output goes through putc_raw() (libsys/head.s), which bit-bangs the
 * byte out of VIA port A bit 1 at 4800 8N1.  There is no input device
 * yet, so read() reports end of file.
 */

#include <errno.h>
#include <unistd.h>

/* The C library declares errno and expects the platform to define it. */
int errno;

extern void putc_raw(int c);

ssize_t write(int fd, const void* buffer, size_t count)
{
	const char* p = buffer;
	size_t i;

	(void)fd;
	for (i = 0; i < count; i++)
		putc_raw(p[i] & 0xFF);
	return (ssize_t)count;
}

ssize_t read(int fd, void* buffer, size_t count)
{
	(void)fd;
	(void)buffer;
	(void)count;
	return 0;
}

int isatty(int fd)
{
	(void)fd;
	return 1;
}

int close(int fd)
{
	(void)fd;
	return 0;
}

off_t lseek(int fd, off_t offset, int whence)
{
	(void)fd;
	(void)offset;
	(void)whence;
	errno = ESPIPE;
	return (off_t)-1;
}
