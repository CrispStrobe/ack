#include <stdlib.h>
#include <unistd.h>
#include <dirent.h>
#include "libsys.h"

#define DIRBUFSIZ 4096

struct _dirstream {
	int fd;
	long size;
	long pos;
	char *buf;
};

#define NDIRS 8
static struct _dirstream dirs[NDIRS];
static char dirbuf[NDIRS][DIRBUFSIZ];
static int dir_used[NDIRS];

DIR *opendir(const char *name)
{
	int i, fd = open(name, 0);

	if (fd < 0)
		return NULL;
	for (i = 0; i < NDIRS; i++)
		if (!dir_used[i]) {
			dir_used[i] = 1;
			dirs[i].fd = fd;
			dirs[i].size = 0;
			dirs[i].pos = 0;
			dirs[i].buf = dirbuf[i];
			return &dirs[i];
		}
	close(fd);
	return NULL;
}

struct dirent *readdir(DIR *dirp)
{
	struct dirent *d;

	for (;;) {
		if (dirp->pos >= dirp->size) {
			long n = _syscall(__NR_getdents, dirp->fd,
			    (quad)dirp->buf, DIRBUFSIZ);
			if (n <= 0) {
				dirp->pos = dirp->size = 0;
				return NULL;
			}
			dirp->size = n;
			dirp->pos = 0;
		}
		d = (struct dirent *)(dirp->buf + dirp->pos);
		if (d->d_reclen == 0) {
			dirp->pos = dirp->size;
			continue;
		}
		dirp->pos += d->d_reclen;
		return d;
	}
}

int closedir(DIR *dirp)
{
	int i, r = close(dirp->fd);

	for (i = 0; i < NDIRS; i++)
		if (dirp == &dirs[i])
			dir_used[i] = 0;
	return r;
}

void rewinddir(DIR *dirp)
{
	(void)lseek(dirp->fd, 0, 0);
	dirp->size = 0;
	dirp->pos = 0;
}

long telldir(DIR *dirp)
{
	return dirp->pos;
}

void seekdir(DIR *dirp, long loc)
{
	dirp->pos = loc;
}
