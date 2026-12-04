/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory,
 *  in the file "Copyright".
 *
 *  Created on: 2019-03-16
 *
 */
#ifndef IO_H_
#define IO_H_

#include <stdio.h>

extern void fatal(char* fmt, ...);
extern void message(char* fmt, ...);
extern void init_ofiles(int firsttime);
extern void close_down(int rc);
/* Status 152 (128 + SIGXCPU) where the interpreter cannot end by SIGXCPU. */
#define INSTRUCTION_LIMIT_STATUS 152
extern void close_down_instruction_limit(unsigned long long executed, unsigned long next_pc);
extern void incr_mess_id(void);
extern FILE* fcreat_high(char* fn);

#endif /* IO_H_ */
