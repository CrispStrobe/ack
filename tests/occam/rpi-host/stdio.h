#ifndef ACK_OCCAM_RPI_HOST_STDIO_H
#define ACK_OCCAM_RPI_HOST_STDIO_H

/* Use ACK's real FILE layout and getc macros in the protocol harness. */
#include <stddef.h>
typedef struct FILE FILE;
#define EOF (-1)
#include <ack/emufile.h>
int fflush(FILE *stream);
void perror(const char *message);
int printf(const char *format, ...);

#endif
