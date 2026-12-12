/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory, 
 *  in the file "Copyright".
 *
 *  Created on: 2019-02-23
 *  
 */
#ifndef PROGS_H_
#define PROGS_H_

void set_inp(void);
void set_outp(void);
struct def;
void make_extfl(struct def *parameters);
void use_std_file(struct def *df);
void use_std_files(void);
void std_files_branch(void);
void std_files_setup(void);

#endif /* PROGS_H_ */
