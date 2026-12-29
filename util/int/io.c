/** @file
    In and output, error messages, etc.
*/

/* $Id$ */

#include <errno.h>
#include <fcntl.h>
#ifdef _WIN32
#include <io.h>
#include <sys/stat.h>
#endif
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>
#include <stdlib.h>
#include <unistd.h>
#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#elif !defined(_WIN32)
#include <sys/resource.h>
#endif
#ifdef __linux__
#include <sys/prctl.h>
#endif

#include "logging.h"
#include "global.h"
#include "mem.h"
#include "int_io.h"
#include "filequota.h"
#include "warn.h"
#include "log.h"
#include "linfil.h"
#include "proctab.h"
#include "segcheck.h"
#include "segment.h"
#include "shadow.h"
#include "whatever.h"
#include "wide.h"

extern int running; /* from main.c */
extern char* prog_name; /* from main.c */
extern char* load_name; /* from init.c */

extern void core_dump(void);

/********  The message file  ********/

extern char mess_file[64]; /* from main.c */
long mess_id; /* Id, to determine unique mess file */
FILE* mess_fp; /* Filepointer of message file */

static void do_fatal(FILE*, char*, va_list);

void incr_mess_id(void)
{ /* for a new child */
	mess_id++;
}

#ifdef LOGGING
extern long inr; /* from log.c */
#endif /* LOGGING */

/********  General file handling  ********/

static int highestfd(int fd);

int fd_limit = 100; /* first non-available file descriptor */

/**	Creates an unbuffered FILE with name "fn"  on the highest
 *  possible file descriptor.
 */
FILE* fcreat_high(char* fn)
{
	int fd;
	FILE* fp;

#ifdef _WIN32
	/* UCRT rejects POSIX group and other permission bits. */
	fd = _creat(fn, _S_IREAD | _S_IWRITE);
#else
	fd = creat(fn, 0644);
#endif
	if (fd == -1)
		return NULL;
	fd = highestfd(fd);
	if ((fp = fdopen(fd, "w")) == NULL)
	{
		int saved_errno = errno;
		close(fd);
		errno = saved_errno;
		return NULL;
	}
	setbuf(fp, (char*)0); /* unbuffered! */
	fd_limit = fd;
	return fp;
}

/**	Moves the (open) file descriptor "fd" to the highest available
 *  position and returns the new "fd".  Does this without knowing
 *  how many fd-s are available.
 */
static int highestfd(int fd)
{

	int newfd, higherfd;

	/* try to get a better fd */
	newfd = dup(fd);
	if (newfd < 0)
	{
		return fd;
	}
	if (newfd > 99)
	{
		/* for systems with an unlimited supply of file descriptors */
		close(newfd);
		return fd;
	}

	/* occupying the new fd, try to do even better */
	higherfd = highestfd(newfd);
	close(fd);
	return higherfd; /* this is a deep one */
}

void init_ofiles(int firsttime)
{
	if (!firsttime)
	{
		size_t len;

		fclose(mess_fp); /* old message file */
		mess_fp = 0;
		len = strlen(mess_file);
		if (len < sizeof(mess_file))
			snprintf(mess_file + len, sizeof(mess_file) - len, "_%ld", mess_id);
	}

	/* Create messagefile */
	if ((mess_fp = fcreat_high(em_file_quota_active() ? "/dev/null" : mess_file)) == NULL)
		fatal("Cannot create messagefile '%s': %s", mess_file, strerror(errno));
	init_wmsg();

	mess_id = 1; /* ID of next child */

#ifdef LOGGING
	open_log(firsttime);
#endif /* LOGGING */
}

/*VARARGS0*/
void fatal(char* fmt, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", prog_name);

	va_start(ap, fmt);
	{
		do_fatal(stderr, fmt, ap);
	}
	va_end(ap);

	if (mess_fp)
	{
		va_start(ap, fmt);
		{
			do_fatal(mess_fp, fmt, ap);
		}
		va_end(ap);
	}

	if (running && !wide_shared_active && !em_file_quota_active())
		core_dump();

	close_down(1);
}

static void close_files(void)
{
	if (mess_fp)
	{
		fclose(mess_fp);
		mess_fp = 0;
	}

#ifdef LOGGING
	close_log();
#endif /* LOGGING */
}

void close_down(int rc)
{
	/* all exits should go through here */
	close_files();
	exit(rc);
}

/* The instruction budget (-n) is exhausted. A program can exit with any
 * status, so a native interpreter ends by SIGXCPU instead, without a core
 * file. The Wasm build has no signals: it notifies its host through
 * Module.onInstructionLimit, then exits with INSTRUCTION_LIMIT_STATUS. */
/* Stop the process the way an exhausted budget does: SIGXCPU natively, so no
 * guest exit status can be mistaken for it, and `status` in Wasm. */
static NORETURN void stop_machine(int status)
{
	close_files();
	fflush(NULL);
#if !defined(__EMSCRIPTEN__) && defined(SIGXCPU)
	{
		sigset_t set;
#ifdef __linux__
		prctl(PR_SET_DUMPABLE, 0, 0, 0, 0);
#endif
#ifdef RLIMIT_CORE
		{
			struct rlimit none = { 0, 0 };
			setrlimit(RLIMIT_CORE, &none);
		}
#endif
		signal(SIGXCPU, SIG_DFL);
		sigemptyset(&set);
		sigaddset(&set, SIGXCPU);
		sigprocmask(SIG_UNBLOCK, &set, 0);
		raise(SIGXCPU);
	}
#endif
	/* Not reached where SIGXCPU terminates the process. */
	exit(status);
}

/* The instruction budget (-n) is exhausted. A program can exit with any
 * status, so a native interpreter ends by SIGXCPU instead, without a core
 * file. The Wasm build has no signals: it notifies its host through
 * Module.onInstructionLimit, then exits with INSTRUCTION_LIMIT_STATUS. */
void close_down_file_quota(const char *code, const char *message)
{
	fprintf(stderr, "%s: %s: %s\n", prog_name, code, message);
	stop_machine(125);
}

void close_down_instruction_limit(unsigned long long executed, unsigned long next_pc)
{
	fprintf(stderr, "%s: instruction limit of %llu exceeded (%llu executed, next EM PC %lu)\n",
	        prog_name, executed, executed, next_pc);
	message("instruction limit of %llu exceeded; program stopped at next EM PC %lu",
	        executed, next_pc);
#ifdef __EMSCRIPTEN__
	/* Public runner budgets are at most 10^12 and EM pointers at most 32 bits. */
	EM_ASM({
		if (typeof Module['onInstructionLimit'] === 'function')
			Module['onInstructionLimit']($0, $1 >>> 0);
	}, (double)executed, next_pc);
#endif
	stop_machine(INSTRUCTION_LIMIT_STATUS);
}

#ifdef LOGGING
static const char* frame_bytes_hex(ptr address, unsigned length, char* result)
{
	static const char digits[] = "0123456789abcdef";
	unsigned i;
	if (!is_in_stack(address, length))
		return NULL;
	for (i = 0; i < length; i++, address++)
	{
		char* pair = result + 2 * i;
		if (st_sh(address) == UNDEFINED || is_st_prot(address))
			pair[0] = pair[1] = '?';
		else
		{
			unsigned byte = (unsigned char)stack_loc(address);
			pair[0] = digits[byte >> 4];
			pair[1] = digits[byte & 15];
		}
	}
	result[2 * length] = '\0';
	return result;
}
#endif

static const char* frame_locals_hex(unsigned long distance, unsigned length, char* result)
{
#ifdef LOGGING
	/* Keep local reads below the return status block and inside declared locals. */
	if (length > distance || distance > p2i(LB) || !pt_valid(PI) ||
	    proctab[PI].pr_nloc < 0 || distance > (unsigned long)proctab[PI].pr_nloc)
		return NULL;
	return frame_bytes_hex(i2p(p2i(LB) - distance), length, result);
#else
	(void)distance;
	(void)length;
	(void)result;
	return NULL;
#endif
}

static const char* frame_arguments_hex(char* result)
{
#if defined(LOGGING) && defined(SEGCHECK)
	const struct frame_arguments_request* args = &line_arguments;
	const size extent = frame_argument_bytes();
	/* The direct caller's cleanup must agree with the compiler metadata.
	 * The extent was checked against the caller's live stack at entry. */
	if (wsize == psize && (wsize == 2 || wsize == 4) &&
	    extent > 0 && args->extent == (unsigned long)extent &&
	    args->length <= args->extent && args->offset <= args->extent - args->length)
		return frame_bytes_hex(AB + args->offset, args->length, result);
#else
	(void)result;
#endif
	return NULL;
}

#ifdef __EMSCRIPTEN__
EMSCRIPTEN_KEEPALIVE int em_frame_local_inspection(void)
{
#ifdef LOGGING
	return 1;
#else
	return 0;
#endif
}

EMSCRIPTEN_KEEPALIVE int em_frame_argument_inspection(void)
{
#if defined(LOGGING) && defined(SEGCHECK)
	return 1;
#else
	return 0;
#endif
}

/* Older binaries export only the EM44 query. Let a new worker distinguish
 * an unsupported model from a supported call with no verified window. */
EMSCRIPTEN_KEEPALIVE int em_frame_argument_inspection_em22(void)
{
	return em_frame_argument_inspection();
}
#endif

/* A source line stop (-E, -B, -S) was reached, just after the LIN or LNI
 * that starts the line: the line has not run yet. Native stderr reports
 * the stop and any requested locals; Wasm calls Module.onLineStop. */
void close_down_line_stop(unsigned long long events, unsigned long long executed, long line,
    const char* file, unsigned long frame, unsigned long next_pc, unsigned long local_distance,
    unsigned local_length)
{
	char local_buffer[2 * FRAME_LOCALS_MAX_BYTES + 1];
	char argument_buffer[2 * FRAME_LOCALS_MAX_BYTES + 1];
	const char* locals = local_length ? frame_locals_hex(local_distance, local_length, local_buffer) : NULL;
	const char* args = line_arguments.length ? frame_arguments_hex(argument_buffer) : NULL;
#ifndef __EMSCRIPTEN__
	/* The Wasm host gets the stop by callback and keeps the guest's stderr clean. */
	fprintf(stderr, "%s: line stop: event %llu, instructions %llu, line %ld, frame %lu, "
	        "next EM PC %lu, file %s\n", prog_name, events, executed, line, frame, next_pc, file);
	if (local_length)
		fprintf(stderr, "%s: frame locals: offset -%lu, length %u, hex %s\n", prog_name,
		    local_distance, local_length, locals ? locals : "unavailable");
	if (line_arguments.length)
		fprintf(stderr, "%s: frame arguments: offset %lu, length %u, hex %s\n", prog_name,
		    line_arguments.offset, line_arguments.length, args ? args : "unavailable");
#endif
	message("line stop at \"%s\", line %ld (line event %llu)", file, line, events);
#ifdef __EMSCRIPTEN__
	EM_ASM({
		if (typeof Module['onLineStop'] === 'function') {
			const stop = ({events: $0, instructionsExecuted: $1, line: $2,
				file: UTF8ToString($3), frame: $4 >>> 0, nextPC: $5 >>> 0});
			if ($7)
				stop.locals = ({
					offset: -($6 >>> 0), length: $7,
					hex: $8 ? String.fromCharCode(...HEAPU8.slice($8, $8 + 2 * $7)) : null
				});
			if ($10)
				stop.arguments = ({offset: $9 >>> 0, length: $10,
					hex: $11 ? String.fromCharCode(...HEAPU8.slice($11, $11 + 2 * $10)) : null});
			Module['onLineStop'](stop);
		}
	}, (double)events, (double)executed, (double)line, file, frame, next_pc,
	    local_distance, local_length, locals, line_arguments.offset, line_arguments.length, args);
#endif
	stop_machine(LINE_STOP_STATUS);
}

static void do_fatal(FILE* fp, char* fmt, va_list ap)
{
	fprintf(fp, "(Fatal error) ");
	if (load_name)
		fprintf(fp, "%s: ", load_name);
	vfprintf(fp, fmt, ap);
	fputc('\n', fp);
}

/*VARARGS0*/
void message(char* fmt, ...)
{
	va_list ap;

	fprintf(mess_fp, "(Message): ");

	va_start(ap, fmt);
	{
		vfprintf(mess_fp, fmt, ap);
	}
	va_end(ap);

	fprintf(mess_fp, " at %s\n", position());
}

char* position(void) /* transient */
{
	static char buff[300];
	char* fn = dt_fname(getFIL());

#ifdef LOGGING
	sprintf(buff, "\"%s\", line %ld, INR = %ld", fn, getLIN(), inr);
#else /* LOGGING */
	sprintf(buff, "\"%s\", line %ld", fn, getLIN());
#endif /* LOGGING */
	return buff;
}

char* dt_fname(ptr p)
{
	return (p ? &data_loc(p) : "<unknown>");
}
