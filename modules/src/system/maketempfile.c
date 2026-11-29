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

#if defined WIN32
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

char* sys_maketempfile(const char* prefix, const char* suffix)
{
	struct timespec ts;
	if (clock_gettime(CLOCK_REALTIME, &ts) != 0)
		return NULL;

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
			return NULL;
		}
		fd = open(filename, O_CREAT|O_EXCL|O_RDWR, 0600);
		if (fd != -1)
		{
			if (close(fd) == 0)
				return filename;
			saved_errno = errno;
			unlink(filename);
			free(filename);
			errno = saved_errno;
			return NULL;
		}
		saved_errno = errno;
		free(filename);
		if (saved_errno != EEXIST)
		{
			errno = saved_errno;
			return NULL;
		}
	}
	errno = EEXIST;
	return NULL;
}
