/* Quotas for a private Windows work directory owned by one interpreter.
 * All mutations pass through the monitor. Keep one extent per file and
 * one set of access flags per descriptor, including dup and dup2 aliases. */
#if defined(_WIN32) && !defined(__EMSCRIPTEN__)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <errno.h>
#include <fcntl.h>
#include <io.h>
#include <string.h>
#include <sys/stat.h>

#include "em_hostio.h"
#include "em_mon.h"
#include "filequota.h"
#include "int_io.h"

extern int fd_limit;
static int enabled;
static unsigned long used;

struct guest_file {
	char name[65];
	unsigned refs;
	unsigned long size;
};
static struct guest_file files[EM_FILE_COUNT];
static struct {
	struct guest_file *file;
	int flags;
} descriptors[EM_FD_LIMIT];

static NORETURN void invalid_path(void)
{
	close_down_file_quota("FILE_PATH", "Invalid Windows EM guest file");
}

static NORETURN void storage_limit(void)
{
	close_down_file_quota("FILE_LIMIT", "EM working directory exceeds its storage limit");
}

static struct guest_file *free_slot(void)
{
	for (int i = 0; i < EM_FILE_COUNT; i++)
		if (!files[i].name[0] && !files[i].refs)
			return &files[i];
	close_down_file_quota("FILE_LIMIT", "EM working directory exceeds 128 files");
	return NULL;
}

static struct guest_file *lookup(const char *path)
{
	for (int i = 0; i < EM_FILE_COUNT; i++) {
		if (!_stricmp(files[i].name, path)) {
			/* Reject alternate casing even on case-sensitive directories. */
			if (strcmp(files[i].name, path))
				invalid_path();
			return &files[i];
		}
	}
	return NULL;
}

static void resize(struct guest_file *file, unsigned long size)
{
	used -= file->size;
	if (size > EM_FILE_BYTES - used)
		storage_limit();
	used += size;
	file->size = size;
}

static void validate_name(const char *path)
{
	size_t stem = strcspn(path, ".");
	if (!em_flat_name(path) || path[strlen(path) - 1] == '.' ||
	    !_stricmp(path, "int.mess") || !_stricmp(path, "int.core") ||
	    (!_stricmp(path, "program.out") && strcmp(path, "program.out")))
		invalid_path();
	/* DOS devices also match when followed by an extension. */
	if ((stem == 3 && (!_strnicmp(path, "CON", 3) || !_strnicmp(path, "AUX", 3) ||
	                   !_strnicmp(path, "PRN", 3) || !_strnicmp(path, "NUL", 3))) ||
	    (stem == 4 && path[3] >= '0' && path[3] <= '9' &&
	     (!_strnicmp(path, "COM", 3) || !_strnicmp(path, "LPT", 3))))
		invalid_path();
}

int em_file_quota_active(void)
{
	return enabled;
}

void em_file_quota_start(const char *image)
{
	WIN32_FIND_DATAW entry;
	HANDLE search;
	int found = 0;
	if (strcmp(image, "program.out"))
		invalid_path();
	for (int fd = 0; fd < 3; fd++) {
		DWORD type;
		if (!em_windows_fd_open(fd))
			invalid_path();
		type = GetFileType((HANDLE)_get_osfhandle(fd));
		if (type != FILE_TYPE_PIPE && type != FILE_TYPE_CHAR)
			invalid_path();
	}
	for (int fd = 3; fd < fd_limit; fd++)
		if (em_windows_fd_open(fd))
			invalid_path();

	search = FindFirstFileW(L"*", &entry);
	if (search == INVALID_HANDLE_VALUE)
		invalid_path();
	do {
		char name[65];
		BY_HANDLE_FILE_INFORMATION info;
		HANDLE handle;
		size_t i;
		if (!wcscmp(entry.cFileName, L".") || !wcscmp(entry.cFileName, L".."))
			continue;
		for (i = 0; entry.cFileName[i]; i++) {
			if (i >= sizeof(name) - 1 || entry.cFileName[i] > 127)
				invalid_path();
			name[i] = (char)entry.cFileName[i];
		}
		name[i] = 0;
		validate_name(name);
		if (entry.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT))
			invalid_path();
		handle = CreateFileW(entry.cFileName, 0, FILE_SHARE_READ | FILE_SHARE_WRITE,
		    NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, NULL);
		if (handle == INVALID_HANDLE_VALUE || !GetFileInformationByHandle(handle, &info) ||
		    info.nNumberOfLinks != 1)
			invalid_path();
		CloseHandle(handle);
		if (!strcmp(name, "program.out")) {
			found = 1;
		} else {
			struct guest_file *file = free_slot();
			if (lookup(name))
				invalid_path();
			strcpy(file->name, name);
			if (info.nFileSizeHigh)
				storage_limit();
			resize(file, info.nFileSizeLow);
		}
	} while (FindNextFileW(search, &entry));
	if (GetLastError() != ERROR_NO_MORE_FILES || !found)
		invalid_path();
	FindClose(search);
	enabled = 1;
}

int em_file_quota_fd_room(int needed)
{
	if (!enabled)
		return 1;
	for (int fd = 3; fd < fd_limit; fd++)
		if (!em_windows_fd_open(fd) && --needed == 0)
			return 1;
	errno = EMFILE;
	return 0;
}

int em_file_quota_path(const char *path)
{
	if (enabled) {
		validate_name(path);
		/* Reject short-name aliases for entries already in the directory. */
		if (strcmp(path, "program.out") && !lookup(path) &&
		    GetFileAttributesA(path) != INVALID_FILE_ATTRIBUTES)
			invalid_path();
	}
	return 1;
}

int em_file_quota_open(const char *path, int flags)
{
	if (enabled && !strcmp(path, "program.out") &&
	    (flags & (EM_O_ACCMODE | EM_O_CREAT | EM_O_TRUNC)))
		invalid_path();
	return 1;
}

/* UCRT _open does not share delete access. Open with FILE_SHARE_DELETE so
 * unlink can remove a name while the last descriptor still owns the bytes. */
int em_quota_open_file(const char *path, int flags, int mode)
{
	struct guest_file *file;
	int fd, access = flags & EM_O_ACCMODE;
	DWORD creation, permissions;
	HANDLE handle;
	if (access == EM_O_ACCMODE || (flags & ~(EM_O_ACCMODE | EM_O_CREAT | EM_O_EXCL |
	    EM_O_TRUNC | EM_O_APPEND)) || (!access && (flags & EM_O_TRUNC))) {
		errno = EINVAL;
		return -1;
	}
	if (!strcmp(path, "program.out"))
		return em_open(path, flags, mode);

	file = lookup(path);
	if (!file && !(flags & EM_O_CREAT)) {
		errno = ENOENT;
		return -1;
	}
	if (!file)
		file = free_slot();
	permissions = access == 0 ? GENERIC_READ :
	    access == 1 ? GENERIC_WRITE : GENERIC_READ | GENERIC_WRITE;
	if (flags & EM_O_CREAT)
		creation = flags & EM_O_EXCL ? CREATE_NEW : flags & EM_O_TRUNC ? CREATE_ALWAYS : OPEN_ALWAYS;
	else
		creation = flags & EM_O_TRUNC ? TRUNCATE_EXISTING : OPEN_EXISTING;
	handle = CreateFileA(path, permissions | FILE_READ_ATTRIBUTES,
	    FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, creation,
	    (mode & _S_IWRITE) ? FILE_ATTRIBUTE_NORMAL : FILE_ATTRIBUTE_READONLY, NULL);
	if (handle == INVALID_HANDLE_VALUE) {
		DWORD error = GetLastError();
		errno = error == ERROR_FILE_EXISTS || error == ERROR_ALREADY_EXISTS ? EEXIST :
		    error == ERROR_FILE_NOT_FOUND ? ENOENT : EACCES;
		return -1;
	}
	strcpy(file->name, path);
	if (flags & EM_O_TRUNC)
		resize(file, 0);
	fd = _open_osfhandle((intptr_t)handle, _O_BINARY | access);
	if (fd < 0) {
		CloseHandle(handle);
		return -1;
	}
	if (fd >= fd_limit)
		invalid_path();
	descriptors[fd].file = file;
	descriptors[fd].flags = flags;
	file->refs++;
	return fd;
}

int em_file_quota_unlink(const char *path)
{
	if (enabled && !strcmp(path, "program.out"))
		invalid_path();
	return 1;
}

void em_quota_removed(const char *path)
{
	struct guest_file *file = lookup(path);
	if (!file)
		invalid_path();
	file->name[0] = 0;
	if (!file->refs)
		resize(file, 0);
}

void em_quota_closed(int fd)
{
	struct guest_file *file = descriptors[fd].file;
	if (file && !--file->refs && !file->name[0])
		resize(file, 0);
	descriptors[fd].file = NULL;
}

void em_quota_duplicated(int source, int target)
{
	if (target >= fd_limit)
		invalid_path();
	if (source == target)
		return;
	em_quota_closed(target);
	descriptors[target] = descriptors[source];
	if (descriptors[target].file)
		descriptors[target].file->refs++;
}

void em_file_quota_write(int fd, int length)
{
	struct guest_file *file;
	__int64 position;
	if (!enabled || length <= 0 || !(file = descriptors[fd].file) ||
	    !(descriptors[fd].flags & EM_O_ACCMODE))
		return;
	position = (descriptors[fd].flags & EM_O_APPEND) ?
	    _lseeki64(fd, 0, SEEK_END) : _telli64(fd);
	if (position < 0)
		invalid_path();
	if (position > EM_FILE_BYTES || length > EM_FILE_BYTES - position ||
	    position + length > file->size + (EM_FILE_BYTES - used))
		storage_limit();
}

void em_quota_written(int fd)
{
	struct guest_file *file = descriptors[fd].file;
	if (file) {
		LARGE_INTEGER size;
		if (!GetFileSizeEx((HANDLE)_get_osfhandle(fd), &size) || size.QuadPart < 0 ||
		    size.QuadPart > EM_FILE_BYTES)
			invalid_path();
		resize(file, (unsigned long)size.QuadPart);
	}
}
#endif
