#ifndef _ACK_FCNTL_H
#define _ACK_FCNTL_H

enum
{
	O_ACCMODE = 3,
	O_RDONLY = 0,
	O_WRONLY = 1,
	O_RDWR = 2,
	O_CREAT = 0100,
	O_EXCL = 0200,
	O_TRUNC = 01000,
	O_APPEND = 02000
};

#endif
