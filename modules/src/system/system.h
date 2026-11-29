/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* RCS: $Id$ */
#ifndef __SYSTEM_INCLUDED__
#define __SYSTEM_INCLUDED__

#include <stdlib.h>
#include <stdio.h>
#include <sys/types.h>

extern off_t sys_filesize(char *);
/* Return the temporary directory location */
extern char* sys_gettmpdir(void);
/* Call another program, preserving argument boundaries and inherited standard
 * streams. Returns a POSIX-style wait status on every host. */
extern int sys_system(const char* prog, const char* const* argv);

/* Extract the base name from a full path specification
 * in "str" and returns it in "dst".
 *
 * "dst" should be large enough to receive the copied
 * data.
 *
 * Supports both DOS and UNIX style paths.
 * */
extern void sys_basename(const char *str, char *dst);

/* Creates a temporary filename, makes it, and returns a malloc'd string
 * containing the filename. On failure, returns NULL and preserves errno.
 * Only name collisions are retried, up to a bounded limit. The caller owns
 * removal of the file and freeing the string on success. */
extern char* sys_maketempfile(const char* prefix, const char* suffix);

/* Create a binary update stream in sys_gettmpdir(), without closing/reopening
 * the exclusively created descriptor. The file is removed automatically on
 * stream close (already unlinked on POSIX). On failure, returns NULL and
 * preserves errno. */
extern FILE* sys_tmpfile(void);

/* Rewind a stream while detecting prior errors and buffered write/seek
 * failures. Returns 0 on success, -1 on failure with errno (EIO when only a
 * pre-existing stream error is known). Does not clear the error indicator. */
extern int sys_rewind(FILE* stream);

#if defined WIN32
/* Really? */
extern char* strndup(const char* s, size_t n);
#endif

/* Sets stdin, stdout or stderr to binary mode --- required on Windows, noop on
 * sane systems. */
extern void sys_setbinarymode(FILE* fp);

/* As system sprintf(), except uses malloc() to allocate a new buffer of the
 * right size for the result. */
extern char* aprintf(const char* format, ...);

#endif /* __SYSTEM_INCLUDED__ */
