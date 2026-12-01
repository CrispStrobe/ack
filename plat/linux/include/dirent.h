#ifndef _DIRENT_H
#define _DIRENT_H

#include <sys/types.h>
#include <stddef.h>

#define MAXNAMLEN 255

struct dirent {
	ino_t d_ino;
	off_t d_off;
	unsigned short d_reclen;
	unsigned char d_type;
	char d_name[MAXNAMLEN + 1];
};

typedef struct _dirstream DIR;

extern DIR *opendir(const char *name);
extern struct dirent *readdir(DIR *dirp);
extern int closedir(DIR *dirp);
extern void rewinddir(DIR *dirp);
extern long telldir(DIR *dirp);
extern void seekdir(DIR *dirp, long loc);

#endif
