#ifndef _SYS_TYPES_H
#define _SYS_TYPES_H

/*
 * The C library's headers need these typedefs; there is no file system layer
 * behind them in this port yet, so pid_t and mode_t only appear in prototypes
 * for functions that win32 does not implement.
 */

typedef long pid_t;
typedef int mode_t;
typedef long time_t;
typedef long suseconds_t;

#endif
