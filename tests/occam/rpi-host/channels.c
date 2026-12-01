#include <errno.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

FILE __stdin, __stdout, __stderr;
static unsigned char input[32], output[128];
static unsigned input_size, input_pos, output_size;
static unsigned polls, raw_reads, checks, flushes, diagnostics;
static int fill_error, flush_error, pending_newline, expected_abort;
static jmp_buf abort_return;

static void check(int ok, const char *name)
{
    checks++;
    if (!ok) {
        printf("FAIL %s\n", name);
        exit(90);
    }
}

static void reset(void)
{
    memset(&__stdin, 0, sizeof(__stdin));
    memset(&__stdout, 0, sizeof(__stdout));
    memset(&__stderr, 0, sizeof(__stderr));
    __stdin._fd = 0;
    __stdin._flags = _IOREAD;
    __stdout._fd = 1;
    __stdout._flags = _IOWRITE;
    __stderr._fd = 2;
    __stderr._flags = _IOWRITE;
    input_size = input_pos = output_size = polls = raw_reads = flushes = diagnostics = 0;
    fill_error = flush_error = pending_newline = expected_abort = 0;
    errno = 0;
    _sys_ttyflags = ONLCR | INLCR | ECHO;
}

int _sys_rawpoll(void)
{
    polls++;
    return input_pos < input_size;
}

unsigned char _sys_rawread(void)
{
    check(input_pos < input_size, "read only after hardware is ready");
    raw_reads++;
    return input[input_pos++];
}

void _sys_rawwrite(unsigned char value)
{
    check(output_size < sizeof(output), "output trace capacity");
    output[output_size++] = value;
}

int __fillbuf(FILE *fp)
{
    unsigned char value;
    fp->_count = 0;
    if (fp->_flags & _IOEOF) return EOF;
    if (fill_error) {
        errno = EIO;
        fp->_flags |= _IOERR;
        return EOF;
    }
    if (read(fp->_fd, &value, 1) != 1) {
        fp->_flags |= _IOERR;
        return EOF;
    }
    return value;
}

int fflush(FILE *fp)
{
    flushes++;
    if (flush_error) {
        errno = EIO;
        return EOF;
    }
    if (fp == stdout && pending_newline) {
        pending_newline = 0;
        return write(1, "\n", 1) == 1 ? 0 : EOF;
    }
    return 0;
}

void perror(const char *message)
{
    check(strcmp(message, "Occam file channel") == 0, "real channel diagnostic");
    diagnostics++;
}

void ocm_test_abort(void)
{
    if (!expected_abort) exit(91);
    longjmp(abort_return, 1);
}

static void expect_read_failure(int error)
{
    expected_abort = 1;
    if (!setjmp(abort_return)) {
        ocm_getc_nowait(stdin);
        check(0, "failed read must abort");
    }
    expected_abort = 0;
    check(diagnostics == 1 && errno == error, "read failure preserves errno");
}

int main(void)
{
    unsigned char buffered[] = {0, 255};
    unsigned char value;
    unsigned i;
    struct byte_case {
        int flags;
        unsigned char raw, wanted;
        unsigned size;
        unsigned char echo[2];
    } cases[] = {
        {0, '\r', '\r', 0, {0, 0}},
        {INLCR, '\r', '\n', 0, {0, 0}},
        {ECHO, '\r', '\r', 1, {'\r', 0}},
        {ECHO | INLCR, '\r', '\n', 1, {'\n', 0}},
        {ECHO | ONLCR, '\r', '\r', 1, {'\r', 0}},
        {ECHO | INLCR | ONLCR, '\r', '\n', 2, {'\n', '\r'}},
        {ONLCR, '\r', '\r', 0, {0, 0}},
        {INLCR | ONLCR, '\r', '\n', 0, {0, 0}},
        {ECHO | INLCR | ONLCR, '\n', '\n', 2, {'\n', '\r'}},
        {0, 0, 0, 0, {0, 0}},
        {ECHO, 255, 255, 1, {255, 0}}
    };

    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        reset();
        _sys_ttyflags = cases[i].flags;
        input[0] = cases[i].raw;
        input_size = 1;
        check(read(0, &value, 1) == 1, "target read returns one byte");
        check(value == (i == 0 && WRONG_EXPECTATION ? 77 : cases[i].wanted),
              "independent UART input-byte oracle");
        check(output_size == cases[i].size &&
              memcmp(output, cases[i].echo, output_size) == 0,
              "independent UART echo-byte oracle");
    }

    reset();
    check(ocm_getc_nowait(stdin) == OCM_NOT_READY && polls == 1 && !raw_reads,
          "empty UART never blocks or consumes input");
    __stdin._count = 2;
    __stdin._ptr = buffered;
    polls = 0;
    check(ocm_getc_nowait(stdin) == 0 && !polls && !raw_reads,
          "buffered NUL precedes hardware polling");
    check(ocm_getc_nowait(stdin) == 255 && !polls && !raw_reads,
          "buffered high byte precedes hardware polling");
    check(ocm_getc_nowait(stdin) == OCM_NOT_READY && polls == 1,
          "poll resumes only after buffered bytes");

    reset();
    _sys_ttyflags = 0;
    input[0] = 0;
    input[1] = 255;
    input_size = 2;
    check(ocm_getc_nowait(stdin) == 0 && polls == 1 && raw_reads == 1,
          "ready NUL is data, not no-input status");
    check(ocm_getc_nowait(stdin) == 255 && polls == 2 && raw_reads == 2,
          "UART byte remains unsigned");
    check(ocm_getc_nowait(stdin) == OCM_NOT_READY && polls == 3 && raw_reads == 2,
          "readiness changes after consumption");

    reset();
    __stdin._flags |= _IOEOF;
    check(ocm_getc_nowait(stdin) == EOF && !polls && !raw_reads,
          "known EOF requires no hardware poll");
    reset();
    __stdin._fd = 3;
    expect_read_failure(EBADF);
    check(!polls && !raw_reads, "invalid descriptor cannot touch UART");
    reset();
    __stdin._flags |= _IOERR;
    errno = EIO;
    expect_read_failure(EIO);
    reset();
    input_size = 1;
    fill_error = 1;
    expect_read_failure(EIO);

    reset();
    pending_newline = 1;
    ocm_file_mode(stdout, C_F_RAW);
    check(flushes == 2 && _sys_ttyflags == 0, "RAW changes actual terminal flags");
    check(output_size == 2 && memcmp(output, "\n\r", 2) == 0,
          "mode change flushes pending text under old flags");
    check(write(1, "\n", 1) == 1 && output_size == 3 && output[2] == '\n',
          "RAW output has no text translation");
    input[0] = '\r';
    input_size = 1;
    check(ocm_getc_nowait(stdin) == '\r' && output_size == 3,
          "RAW input preserves CR and disables echo");
    ocm_file_mode(stderr, C_F_TEXT);
    check(flushes == 4 && _sys_ttyflags == (INLCR | ONLCR | ECHO),
          "TEXT restores actual terminal flags");
    input[1] = '\r';
    input_size = 2;
    check(ocm_getc_nowait(stdin) == '\n' && output_size == 5 &&
          output[3] == '\n' && output[4] == '\r',
          "TEXT input maps CR and echoes using real output routine");

    reset();
    flush_error = expected_abort = 1;
    if (!setjmp(abort_return)) {
        ocm_file_mode(stdout, C_F_RAW);
        check(0, "failed mode flush must abort");
    }
    expected_abort = 0;
    check(errno == EIO && diagnostics == 1 && _sys_ttyflags == (INLCR | ONLCR | ECHO),
          "failed mode change preserves terminal flags");
    reset();
    check(read(0, &value, 0) == 0 && !raw_reads, "zero-sized read does not consume input");
    check(read(3, &value, 1) == -1 && errno == EBADF && !raw_reads,
          "target read rejects invalid descriptor");
    printf("%u RPI channel and UART checks passed\n", checks);
    return 0;
}
