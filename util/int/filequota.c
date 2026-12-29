/* Logical guest-file quotas for a caller-owned, flat working directory. */
#include "filequota.h"

#ifdef EM_HAS_FILE_QUOTA
#include <stdio.h>
#include <string.h>

/* No image or directory access for the standalone capability query. */
void em_file_quota_report(void)
{
	printf("ack-em-file-limits 1 %d %d\n", EM_FILE_COUNT, EM_FILE_BYTES);
}

static int alphanumeric(unsigned char c)
{
	return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
}

int em_flat_name(const char *path)
{
	size_t i;
	if (!alphanumeric(path[0]) && path[0] != '_')
		return 0;
	for (i = 1; path[i]; i++)
		if (i >= 64 || (!alphanumeric(path[i]) && !strchr("_.-", path[i])))
			return 0;
	return 1;
}
#endif

#if defined(__linux__) && !defined(__EMSCRIPTEN__)
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "em_mon.h"
#include "int_io.h"

static int enabled;
static struct stat load_image;
static struct stat console[3];
extern int fd_limit;

struct usage {
	dev_t devices[EM_FILE_COUNT];
	ino_t inodes[EM_FILE_COUNT];
	unsigned count;
	off_t bytes;
};

static int same_file(const struct stat *a, const struct stat *b)
{
	return a->st_dev == b->st_dev && a->st_ino == b->st_ino;
}

static int is_console(const struct stat *file)
{
	for (int fd = 0; fd < 3; fd++)
		if (same_file(file, &console[fd]))
			return 1;
	return 0;
}

static void add_file(struct usage *usage, const struct stat *file)
{
	for (unsigned i = 0; i < usage->count; i++)
		if (usage->devices[i] == file->st_dev && usage->inodes[i] == file->st_ino)
			return;
	if (usage->count == EM_FILE_COUNT)
		close_down_file_quota("FILE_LIMIT", "EM working directory exceeds 128 files");
	if (file->st_size < 0 || file->st_size > EM_FILE_BYTES - usage->bytes)
		close_down_file_quota("FILE_LIMIT", "EM working directory exceeds its storage limit");
	usage->devices[usage->count] = file->st_dev;
	usage->inodes[usage->count++] = file->st_ino;
	usage->bytes += file->st_size;
}

static struct usage measure(void)
{
	struct usage usage = {0};
	DIR *directory = opendir(".");
	struct dirent *entry;
	struct stat file;
	if (!directory)
		close_down_file_quota("FILE_PATH", "Cannot read the EM working directory");
	for (;;) {
		errno = 0;
		entry = readdir(directory);
		if (!entry) {
			if (errno)
				close_down_file_quota("FILE_PATH", "Cannot read the EM working directory");
			break;
		}
		const char *name = entry->d_name;
		if (!strcmp(name, ".") || !strcmp(name, ".."))
			continue;
		if (!em_flat_name(name) || !strcmp(name, "int.mess") || !strcmp(name, "int.core") ||
		    lstat(name, &file) < 0 || !S_ISREG(file.st_mode) || file.st_nlink != 1 ||
		    is_console(&file))
			close_down_file_quota("FILE_PATH", "Invalid entry in the EM working directory");
		if (!strcmp(name, "program.out")) {
			if (!same_file(&file, &load_image))
				close_down_file_quota("FILE_PATH", "program.out must be the loaded EM image");
		} else {
			if (same_file(&file, &load_image))
				close_down_file_quota("FILE_PATH", "Store the EM image as program.out or outside the work directory");
			add_file(&usage, &file);
		}
	}
	closedir(directory);

	/* An open descriptor keeps an unlinked file's storage and count live.
	 * Device/inode deduplication also handles aliases created by dup(). */
	for (int fd = 3; fd < fd_limit; fd++)
		if (fstat(fd, &file) == 0 && S_ISREG(file.st_mode) && file.st_nlink == 0 &&
		    !is_console(&file))
			add_file(&usage, &file);
	return usage;
}

int em_file_quota_active(void)
{
	return enabled;
}

void em_file_quota_start(const char *image)
{
	for (int fd = 0; fd < 3; fd++)
		if (fstat(fd, &console[fd]) < 0)
			close_down_file_quota("FILE_PATH", "The EM runner needs all three standard streams");
	for (int fd = 3; fd < fd_limit; fd++)
		if (fcntl(fd, F_GETFD) >= 0)
			close_down_file_quota("FILE_PATH", "Unexpected inherited EM file descriptor");
	if (stat(image, &load_image) < 0 || !S_ISREG(load_image.st_mode))
		close_down_file_quota("FILE_PATH", "Cannot read the EM load image");
	measure();
	enabled = 1;
}

int em_file_quota_fd_room(int needed)
{
	if (!enabled)
		return 1;
	for (int fd = 3; fd < fd_limit; fd++)
		if (fcntl(fd, F_GETFD) < 0 && errno == EBADF && --needed == 0)
			return 1;
	errno = EMFILE;
	return 0;
}

int em_file_quota_path(const char *path)
{
	if (enabled && (!em_flat_name(path) || !strcmp(path, "int.mess") || !strcmp(path, "int.core")))
		close_down_file_quota("FILE_PATH", "Invalid EM guest filename");
	return 1;
}

int em_file_quota_open(const char *path, int flags)
{
	if (!enabled)
		return 1;
	if (!strcmp(path, "program.out") && (flags & (EM_O_ACCMODE | EM_O_CREAT | EM_O_TRUNC)))
		close_down_file_quota("FILE_PATH", "The loaded EM image is read-only");
	if (flags & EM_O_CREAT) {
		struct stat file;
		if (lstat(path, &file) < 0 && errno == ENOENT && measure().count == EM_FILE_COUNT)
			close_down_file_quota("FILE_LIMIT", "EM working directory exceeds 128 files");
	}
	return 1;
}

int em_file_quota_unlink(const char *path)
{
	if (enabled && !strcmp(path, "program.out"))
		close_down_file_quota("FILE_PATH", "The loaded EM image is read-only");
	return 1;
}

void em_file_quota_write(int fd, int length)
{
	struct stat file;
	off_t position;
	int flags;
	if (!enabled || fd < 3 || length <= 0 ||
	    fstat(fd, &file) < 0 || !S_ISREG(file.st_mode) || is_console(&file))
		return;
	if (same_file(&file, &load_image))
		close_down_file_quota("FILE_PATH", "The loaded EM image is read-only");
	flags = fcntl(fd, F_GETFL);
	if (flags < 0 || (flags & O_ACCMODE) == O_RDONLY)
		return;
	position = (flags & O_APPEND) ? file.st_size : lseek(fd, 0, SEEK_CUR);
	if (position < 0)
		return;
	/* Check the extent without overflowing off_t on a large seek. */
	if (position > EM_FILE_BYTES || length > EM_FILE_BYTES - position)
		close_down_file_quota("FILE_LIMIT", "EM working directory exceeds its storage limit");
	if (position + length > file.st_size &&
	    position + length - file.st_size > EM_FILE_BYTES - measure().bytes)
		close_down_file_quota("FILE_LIMIT", "EM working directory exceeds its storage limit");
}
#endif
