/*  Copyright (c) 2019 ACK Project.
 *  See the copyright notice in the ACK home directory, 
 *  in the file "Copyright".
 *
 *  
 */
#ifndef UTIL_H_
#define UTIL_H_

#ifndef NORETURN
#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L
#define NORETURN _Noreturn
#else
#define NORETURN
#endif
#endif

NORETURN void error(char *s, ...);
#ifdef DIAGOPT
void optim(int n);
#endif

#endif /* UTIL_H_ */
