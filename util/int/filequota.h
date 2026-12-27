#ifndef EM_FILEQUOTA_H
#define EM_FILEQUOTA_H

#if defined(__linux__) && !defined(__EMSCRIPTEN__)
void em_file_quota_report(void);
int em_file_quota_active(void);
void em_file_quota_start(const char *image);
int em_file_quota_path(const char *path);
int em_file_quota_fd_room(int needed);
int em_file_quota_open(const char *path, int flags);
int em_file_quota_unlink(const char *path);
void em_file_quota_write(int fd, int length);
#else
static inline int em_file_quota_active(void) { return 0; }
static inline int em_file_quota_fd_room(int needed) { (void)needed; return 1; }
static inline int em_file_quota_path(const char *path) { (void)path; return 1; }
static inline int em_file_quota_open(const char *path, int flags) { (void)path; (void)flags; return 1; }
static inline int em_file_quota_unlink(const char *path) { (void)path; return 1; }
static inline void em_file_quota_write(int fd, int length) { (void)fd; (void)length; }
#endif

#endif
