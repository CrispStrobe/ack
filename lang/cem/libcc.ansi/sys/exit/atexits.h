#ifndef ATEXITS_H
#define ATEXITS_H

/* C requires room for at least 32. The table is linked only when a
 * program calls atexit(), so other programs pay nothing for it. */
#define NEXITS 32

/* exit() calls these when set: the first is set by atexit() and calls
 * the registered functions, the second by stdio when a stream buffers
 * output, and flushes the streams. So a program that uses neither links
 * neither the atexit table nor stdio's cleanup. */
extern void (*__exit_atexit)(void);
extern void (*__exit_stdio)(void);

#endif
