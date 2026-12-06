/* $Source$
 * $State$
 * $Revision$
 */

#ifndef WIN32_LIBSYS_H
#define WIN32_LIBSYS_H

/*
 * The types and the handful of kernel32 entry points that libsys uses.  Each
 * function is a thunk in win32.s which tail-jumps into the PE import address
 * table; see the comment there.  Nothing else in the system calls kernel32
 * directly.
 */

typedef void* HANDLE;
typedef unsigned long DWORD;

extern HANDLE k32_GetStdHandle(long which);
extern int k32_WriteFile(
    HANDLE handle, const void* buffer, DWORD count, DWORD* written, void* overlapped);
extern int k32_ReadFile(HANDLE handle, void* buffer, DWORD count, DWORD* read, void* overlapped);
extern void k32_ExitProcess(int status);
extern void* k32_VirtualAlloc(void* address, DWORD size, DWORD type, DWORD protect);
extern char* k32_GetCommandLineA(void);
extern DWORD k32_GetFileType(HANDLE handle);
extern long k32_SetFilePointer(HANDLE handle, long distance, long* distancehigh, DWORD method);

/* Argument for GetStdHandle. */

#define WIN32_STD_INPUT (-10L)
#define WIN32_STD_OUTPUT (-11L)
#define WIN32_STD_ERROR (-12L)

/* Arguments for VirtualAlloc. */

#define WIN32_MEM_COMMIT 0x1000UL
#define WIN32_MEM_RESERVE 0x2000UL
#define WIN32_PAGE_READWRITE 0x04UL

/* Results for GetFileType. */

#define WIN32_FILE_TYPE_CHAR 0x0002UL

/* The handle that file descriptor fd refers to: one of the three standard
 * handles, or the handle itself for a descriptor made from one. */

extern HANDLE win32_handle(int fd);

#endif
