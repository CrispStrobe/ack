#ifndef _ACK_FCNTL_H
#define _ACK_FCNTL_H

/* Same stable file/status flag ABI as full EM. Ordinary access-only open
 * still emits MON5; the optional host profile also implements MON62/63. */
#define O_RDONLY 0
#define O_WRONLY 1
#define O_RDWR 2
#define O_CREAT 0100
#define O_EXCL 0200
#define O_TRUNC 01000
#define O_APPEND 02000
#define O_NONBLOCK 04000
#define F_GETFL 3
#define F_SETFL 4

#endif
