#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/*
 * The win32 platform has no file or terminal layer of its own yet: there is
 * no open(), no termios and no sys/stat.h.  So nothing here asks the C
 * library to enable O_TEXT/O_BINARY translation or termios, and programs read
 * and write through the console handles, or through a handle they were
 * given as a descriptor.
 */

#endif
