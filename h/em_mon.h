/* Host-independent extensions to the Version 7 EM monitor interface. */
#ifndef ACK_EM_MON_H
#define ACK_EM_MON_H

/* Three word arguments: fd, command, flags. Return value, then errno (0 on
 * success), following the ordinary EM monitor convention. */
#define EM_MON_FCNTL 62
/* Pointer path, word flags, word mode. MON 5 retains its two-argument V7 ABI. */
#define EM_MON_OPEN 63
#define EM_F_GETFL 3
#define EM_F_SETFL 4
#define EM_O_ACCMODE 3
#define EM_O_CREAT 0100
#define EM_O_EXCL 0200
#define EM_O_TRUNC 01000
#define EM_O_NONBLOCK 04000
#define EM_O_APPEND 02000

#define EM_TIOCGETP (('t' << 8) | 8)
#define EM_TIOCSETP (('t' << 8) | 9)
#define EM_TIOCSETN (('t' << 8) | 10)

#endif
