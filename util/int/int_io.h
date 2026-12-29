/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory,
 *  in the file "Copyright".
 *
 *  Created on: 2019-03-16
 *
 */
#ifndef ACK_EM_INT_IO_H
#define ACK_EM_INT_IO_H

#include <stdio.h>

#ifndef NORETURN
#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L
#define NORETURN _Noreturn
#else
#define NORETURN
#endif
#endif

extern NORETURN void fatal(char* fmt, ...);
extern void message(char* fmt, ...);
extern void init_ofiles(int firsttime);
extern NORETURN void close_down(int rc);
extern NORETURN void close_down_file_quota(const char *code, const char *message);
#ifdef _WIN32
/* --stop-status tags the low byte. See native-em-runner.mjs. */
extern int em_tag_status;
#define EM_EXIT_TAG 0x1000
#define EM_STOP_TAG 0x2000
#endif
/* Status 152 (128 + SIGXCPU) where the interpreter cannot end by SIGXCPU. */
#define INSTRUCTION_LIMIT_STATUS 152
extern NORETURN void close_down_instruction_limit(unsigned long long executed, unsigned long next_pc);
#define LINE_STOP_STATUS 153
#define FRAME_LOCALS_MAX_BYTES 64
struct frame_arguments_request
{
    unsigned long offset;
    unsigned length;
    unsigned long extent;
};
extern struct frame_arguments_request line_arguments;
extern NORETURN void close_down_line_stop(unsigned long long events, unsigned long long executed, long line,
    const char* file, unsigned long frame, unsigned long next_pc, unsigned long local_distance,
    unsigned local_length);
extern void incr_mess_id(void);
extern FILE* fcreat_high(const char* fn);

#endif /* ACK_EM_INT_IO_H */
