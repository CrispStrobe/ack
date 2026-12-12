#ifndef _ACK_PLAT_H
#define _ACK_PLAT_H

/* stc15w: native 8051 code (mach/i51) for the STC15W408AS, 256 bytes of xdata. */

#define ACKCONF_WANT_EMULATED_TIME 0
#define ACKCONF_WANT_STANDARD_SIGNALS 0

/* printf/scanf: the integer formatter (lang/cem/libcc.ansi/i51/doprnt.c),
 * whose %e %f %g are linked only into a program that passes a floating
 * value to a variadic function (i51/fltfmt.s in libfp.a, which
 * the descr links ahead of libc.a; the compiler's -F references it).
 * Likewise scanf's %e %f %g, for a floating pointer. ack -fp links both
 * always, -nofp never (mach/i51/README). */
#ifndef ACKCONF_WANT_STDIO_FLOAT
#define ACKCONF_WANT_STDIO_FLOAT 0
#endif

/* Pascal file buffers. The descr passes the same value to the Pascal
 * compiler as -B, so record and runtime agree. */
#define PC_BUFLEN 1

#define BUFSIZ 64

/* stdio on the console: every stream unbuffered, so that a program
 * using stdio links no malloc and does no work at exit
 * (lang/cem/libcc.ansi/headers/ack/config.h). fopen has no files to
 * open here; FOPEN_MAX sizes the stream table and the input bytes. */
#define ACKCONF_WANT_STDIO_BUFFERING 0
#define FOPEN_MAX 8

/* Runtime errors (Pascal, Modula-2, BASIC) by number: each language's
 * message table is about 1 KB. */
#define ACKCONF_WANT_RUNTIME_ERROR_TEXT 0

/* No Unix signals exist on the bare-metal monitor. Keep EM trap handling,
 * without reserving the Unix-signal translation tables in every M2 program. */
#define ACKCONF_M2_UNIX_SIGNALS 0

/* The i51 backend currently emits debug labels, not runtime LIN/FIL state.
 * Do not interpret ordinary xdata at addresses 0/4 as source metadata. */
#define ACKCONF_WANT_RUNTIME_SOURCE_CONTEXT 0

/* BASIC owns every monitor signal handler; use its equivalent direct EM
 * dispatch without an otherwise redundant generic C signal table. */
#define ACKCONF_BASIC_EM_TRAPS 1

/* BASIC: no user file channels (there is no file system; OPEN is error 27):
 * the channel table costs 10 bytes of RAM per channel. */
#define ACKCONF_BASIC_CHANNELS 0
/* Modula-2 Streams buffers (three are static: input, output, error). */
#define ACKCONF_M2_BUFSIZ 16
/* Modula-2 OpenStream reuses closed stream records only: there is no file
 * system, and console programs do not link Storage for it. */
#define ACKCONF_M2_STREAMS_HEAP 0

/* Modula-2 InOut on file descriptors 0, 1 and 2 (a character at a time),
 * without Streams and Traps; only "-" opens (lang/m2/libm2/InOut.mod). */
#define ACKCONF_M2_INOUT_DIRECT 1
/* Modula-2 InOut number buffer: WriteInt etc. use twice this in stack. */
#define ACKCONF_M2_NUMBUF 32
/* Modula-2: no 0x66 fill of the bss at start (lang/m2/libm2/init.c). */
#define ACKCONF_M2_KILLBSS 0
/* Modula-2: .start passes argc 0, so _m_a_i_n does not save argc and argv
 * (lang/m2/libm2/head_m2.e). */
#define ACKCONF_M2_NO_ARGS 1

/* Pascal: write('string') copies the string itself instead of going
 * through _wss and _wstrin (lang/pc/libpc/wrs.c). */
#define ACKCONF_PC_FLATWRITE 1

/* Pascal: at the end of the program flush the files that were written to,
 * without closing any (lang/pc/include/pc_file.h); an empty program links
 * no file output. INPUT and OUTPUT are set up by one helper. */
#define ACKCONF_PC_EXIT_FLUSH 1
#define ACKCONF_PC_SMALL_INI 1
#define ACKCONF_PC_DRIVERS 1
/* write() to the console (mon.s) always writes it all */
#define ACKCONF_PC_WRITE_OK 1

#endif
