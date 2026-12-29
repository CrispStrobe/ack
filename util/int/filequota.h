#ifndef EM_FILEQUOTA_H
#define EM_FILEQUOTA_H

#define EM_FD_LIMIT 100

#if (defined(__linux__) || defined(_WIN32)) && !defined(__EMSCRIPTEN__)
#define EM_HAS_FILE_QUOTA 1
enum { EM_FILE_COUNT = 128, EM_FILE_BYTES = 5 * 1024 * 1024 };
int em_flat_name(const char *path);
void em_file_quota_report(void);
int em_file_quota_active(void);
void em_file_quota_start(const char *image);
int em_file_quota_path(const char *path);
int em_file_quota_fd_room(int needed);
int em_file_quota_open(const char *path, int flags);
int em_file_quota_unlink(const char *path);
void em_file_quota_write(int fd, int length);
#ifdef _WIN32
int em_quota_open_file(const char *path, int flags, int mode);
void em_quota_closed(int fd);
void em_quota_duplicated(int source, int target);
void em_quota_removed(const char *path);
void em_quota_written(int fd);
#endif
#else
static inline int em_file_quota_active(void) { return 0; }
static inline int em_file_quota_fd_room(int needed) { (void)needed; return 1; }
static inline int em_file_quota_path(const char *path) { (void)path; return 1; }
static inline int em_file_quota_open(const char *path, int flags) { (void)path; (void)flags; return 1; }
static inline int em_file_quota_unlink(const char *path) { (void)path; return 1; }
static inline void em_file_quota_write(int fd, int length) { (void)fd; (void)length; }
#endif

#endif
