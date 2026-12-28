/* $Source$
 * $State$
 * $Revision$
 */

#ifndef WIN32_LIBSYS_H
#define WIN32_LIBSYS_H

/*
 * The types and the handful of kernel32 entry points that libsys uses.  Each
 * function is a thunk in win32.s that adapts ACK's calling convention before
 * calling through the PE import address table.
 */

typedef void* HANDLE;
typedef unsigned long DWORD;
typedef struct {
	DWORD low;
	DWORD high;
} WIN32_FILETIME;

extern HANDLE k32_GetStdHandle(long which);
extern int k32_WriteFile(
    HANDLE handle, const void* buffer, DWORD count, DWORD* written, void* overlapped);
extern int k32_ReadFile(HANDLE handle, void* buffer, DWORD count, DWORD* read, void* overlapped);
extern void k32_ExitProcess(int status);
extern void* k32_VirtualAlloc(void* address, DWORD size, DWORD type, DWORD protect);
extern char* k32_GetCommandLineA(void);
extern DWORD k32_GetFileType(HANDLE handle);
extern long k32_SetFilePointer(HANDLE handle, long distance, long* distancehigh, DWORD method);
extern int k32_CloseHandle(HANDLE handle);
extern HANDLE k32_CreateFileA(const char* path, DWORD desired, DWORD share, void* security,
    DWORD disposition, DWORD attributes, HANDLE template);
extern unsigned long k32_GetCurrentProcessId(void);
extern int k32_DeleteFileA(const char* path);
extern DWORD k32_GetLastError(void);
extern void k32_GetSystemTimeAsFileTime(WIN32_FILETIME* time);

/* Argument for GetStdHandle. */

#define WIN32_STD_INPUT (-10L)
#define WIN32_STD_OUTPUT (-11L)
#define WIN32_STD_ERROR (-12L)

/* Arguments for VirtualAlloc. */

#define WIN32_MEM_COMMIT 0x1000UL
#define WIN32_MEM_RESERVE 0x2000UL
#define WIN32_PAGE_READWRITE 0x04UL

/* Arguments for CreateFileA. */

#define WIN32_GENERIC_READ 0x80000000UL
#define WIN32_GENERIC_WRITE 0x40000000UL
#define WIN32_FILE_SHARE_ALL 0x00000007UL /* read | write | delete */
#define WIN32_FILE_ATTRIBUTE_NORMAL 0x00000080UL

/* Results for GetFileType. */

#define WIN32_FILE_TYPE_CHAR 0x0002UL

/* The handle that file descriptor fd refers to: one of the three standard
 * handles, or the handle itself for a descriptor made from one. */

extern HANDLE win32_handle(int fd);

#endif
