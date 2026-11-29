/*  Copyright (c) 2022. See the file License in
 *  the root directory for more information.
 */
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#include <fcntl.h>
#include <errno.h>
#include <unistd.h>
#include "system.h"
#include "astring.h"

#ifndef O_BINARY
#define O_BINARY 0
#endif

#if defined(_WIN32) || defined(WIN32)
static unsigned temper(unsigned x)
{
	x ^= x>>11;
	x ^= x<<7 & 0x9D2C5680;
	x ^= x<<15 & 0xEFC60000;
	x ^= x>>18;
	return x;
}

static int rand_r(unsigned *seed)
{
	*seed = *seed * 1103515245 + 12345;
	return temper(*seed)/2;
}
#endif

static int create_tempfile(const char* prefix, const char* suffix,
	int flags, char** result)
{
	struct timespec ts;
	if (clock_gettime(CLOCK_REALTIME, &ts) != 0)
		return -1;

	unsigned int seed = (unsigned int)(intptr_t)prefix
		^ (unsigned int)ts.tv_sec ^ (unsigned int)ts.tv_nsec;
	const char* tempdir = sys_gettmpdir();

	/* A broken random source or a hostile directory must not hang a build. */
	for (unsigned int attempt = 0; attempt < 128; attempt++)
	{
		unsigned int hash = rand_r(&seed);
		char* filename = aprintf("%s/ack.%s-%x%s%s",
			tempdir, prefix, hash,
			((*suffix == 0) || (*suffix == '.')) ? "" : ".",
			suffix);
		int fd;
		int saved_errno;
		if (!filename)
		{
			errno = ENOMEM;
			return -1;
		}
		fd = open(filename, O_CREAT|O_EXCL|O_RDWR|O_BINARY|flags, 0600);
		if (fd != -1)
		{
			*result = filename;
			return fd;
		}
		saved_errno = errno;
		free(filename);
		if (saved_errno != EEXIST)
		{
			errno = saved_errno;
			return -1;
		}
	}
	errno = EEXIST;
	return -1;
}

char* sys_maketempfile(const char* prefix, const char* suffix)
{
	char* filename;
	int saved_errno;
	int fd = create_tempfile(prefix, suffix, 0, &filename);
	if (fd == -1)
		return NULL;
	if (close(fd) == 0)
		return filename;
	saved_errno = errno;
	unlink(filename);
	free(filename);
	errno = saved_errno;
	return NULL;
}

FILE* sys_tmpfile(void)
{
	char* filename;
	FILE* stream;
	int saved_errno;
	int flags = 0;
#if defined(_WIN32) || defined(WIN32)
	/* Windows cannot unlink an ordinary open file. Ask the runtime to remove
	 * this private file when its last descriptor is closed instead. */
	flags = O_TEMPORARY;
#endif
	int fd = create_tempfile("stream", "dat", flags, &filename);
	if (fd == -1)
		return NULL;
#if !defined(_WIN32) && !defined(WIN32)
	if (unlink(filename) != 0)
	{
		saved_errno = errno;
		close(fd);
		free(filename);
		errno = saved_errno;
		return NULL;
	}
#endif
	free(filename);
	stream = fdopen(fd, "w+b");
	if (!stream)
	{
		saved_errno = errno;
		close(fd);
		errno = saved_errno;
	}
	return stream;
}

/* Unlike rewind(), report a buffered write/seek failure and do not clear an
 * already-recorded stream error before the caller has checked it. */
int sys_rewind(FILE* stream)
{
	if (ferror(stream))
	{
		errno = EIO;
		return -1;
	}
	return fseek(stream, 0, SEEK_SET);
}
