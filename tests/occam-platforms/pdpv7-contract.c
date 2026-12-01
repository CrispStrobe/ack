/* Host control for the real adapter's V7 ABI and explicit input boundary.
 * These fake syscalls are test observations, not a target runtime or V7 OS. */
#include <errno.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int test_fstat(int, void *);
static long test_lseek(int, long, int);
static int test_ioctl(int, unsigned int, void *);
static int test_fileno(FILE *);
static int test_getc(FILE *);
static int test_ferror(FILE *);
static int test_fputs(const char *, FILE *);
static void test_perror(const char *);
static void test_abort(void);

#define fstat test_fstat
#define lseek test_lseek
#define ioctl test_ioctl
#define fileno test_fileno
#define getc test_getc
#define ferror test_ferror
#define fputs test_fputs
#define perror test_perror
#define abort test_abort
#include "../../lang/occam/lib/adapters/pdpv7.c"
#undef fstat
#undef lseek
#undef ioctl
#undef fileno
#undef getc
#undef ferror
#undef fputs
#undef perror
#undef abort

static jmp_buf failure;
static int stat_error, seek_error, read_error, get_error, set_error;
static int getc_calls, seek_calls, set_calls, stat_calls, next_byte;
static unsigned short file_mode, tty_flags, written_flags;
static int diagnostic_errno;
static const char *diagnostic;
static int allow_abort;

static void insist(int condition, const char *what)
{
    if (!condition) {
        fprintf(stderr, "contract failure: %s\n", what);
        exit(1);
    }
}

static void reset(void)
{
    stat_error = seek_error = read_error = get_error = set_error = 0;
    getc_calls = seek_calls = set_calls = stat_calls = 0;
    next_byte = 255;
    file_mode = 0100000;
    tty_flags = written_flags = 0;
    diagnostic_errno = 0;
    diagnostic = NULL;
    allow_abort = 0;
}

static int test_fileno(FILE *fp) { return 7; }
static int test_fstat(int fd, void *buffer)
{
    unsigned short *words = buffer;
    insist(fd == 7, "fstat descriptor");
    ++stat_calls;
    if (stat_error) { errno = stat_error; return -1; }
    memset(words, 0, 30);
    words[2] = file_mode;
    return 0;
}
static long test_lseek(int fd, long offset, int whence)
{
    insist(fd == 7 && offset == 0 && whence == 1, "nonmutating V7 tell");
    ++seek_calls;
    if (seek_error) { errno = seek_error; return -1; }
    return 123;
}
static int test_getc(FILE *fp)
{
    ++getc_calls;
    insist(stat_calls == 1 && seek_calls == 1, "read follows both eligibility checks");
    return next_byte;
}
static int test_ferror(FILE *fp) { errno = read_error; return read_error != 0; }
static int test_fputs(const char *message, FILE *fp) { diagnostic = message; return 0; }
static void test_perror(const char *message) { diagnostic = message; diagnostic_errno = errno; }
static void test_abort(void)
{
    insist(allow_abort, "unexpected adapter abort");
    longjmp(failure, 1);
}
static int test_ioctl(int fd, unsigned int request, void *buffer)
{
    unsigned char *bytes = buffer;
    struct v7_sgtty *tty = buffer;
    insist(fd == 7, "ioctl descriptor");
    if (request == 0x7408) {
        if (get_error) { errno = get_error; return -1; }
        bytes[0] = 13; bytes[1] = 12; bytes[2] = '#'; bytes[3] = '@';
        tty->flags = tty_flags;
    } else {
        insist(request == 0x7409, "V7 TIOCSETP request");
        insist(bytes[0] == 13 && bytes[1] == 12 && bytes[2] == '#' && bytes[3] == '@',
               "mode change preserves speed/erase/kill bytes");
        ++set_calls;
        written_flags = tty->flags;
        if (set_error) { errno = set_error; return -1; }
    }
    return 0;
}

static void reject_read(const char *name, int expected_errno, int expected_seek)
{
    allow_abort = 1;
    if (setjmp(failure) == 0) {
        (void)ocm_getc_nowait(stdin);
        insist(0, "unsupported/error input returned");
    }
    insist(getc_calls == 0 && seek_calls == expected_seek, "rejected input never reads");
    insist(diagnostic && diagnostic_errno == expected_errno, "input rejection diagnostic");
    if (!expected_errno)
        insist(!strcmp(diagnostic, "Occam V7 input requires a seekable regular file\n"), "unsupported input message");
    printf("%s passed\n", name);
}

int main(int argc, char **argv)
{
    int byte;
    reset();
    if (argc == 2 && !strcmp(argv[1], "--wrong-expectation")) {
        if (ocm_getc_nowait(stdin) != 0) {
            puts("PDP V7 contract rejected wrong expectation");
            return 91;
        }
        return 1;
    }
    for (byte = 0; byte <= 255; byte += 255) {
        reset(); next_byte = byte;
        insist(ocm_getc_nowait(stdin) == byte && getc_calls == 1, "unsigned regular-file byte");
        printf("regular-byte-%d passed\n", byte);
    }
    reset(); next_byte = EOF;
    insist(ocm_getc_nowait(stdin) == EOF, "regular-file EOF");
    puts("regular-eof passed");
    reset(); file_mode = 0020000; reject_read("character-device", 0, 0);
    reset(); file_mode = 0060000; reject_read("block-device", 0, 0);
    reset(); file_mode = 0040000; reject_read("directory", 0, 0);
    reset(); file_mode = 0; reject_read("unknown-file-type", 0, 0);
    reset(); seek_error = ESPIPE; reject_read("pipe-with-regular-inode", 0, 1);
    reset(); stat_error = EBADF; reject_read("invalid-descriptor", EBADF, 0);
    reset(); seek_error = EIO; reject_read("seek-error", EIO, 1);
    reset(); next_byte = EOF; read_error = EIO; allow_abort = 1;
    if (setjmp(failure) == 0) { ocm_getc_nowait(stdin); insist(0, "read error returned"); }
    insist(getc_calls == 1 && diagnostic_errno == EIO, "read error diagnostic");
    puts("read-error passed");
    reset(); tty_flags = 0100 | 0010 | 0020;
    ocm_file_mode(stdout, C_F_RAW);
    insist(set_calls == 1 && written_flags == (0100 | 0040), "raw mode and preserved parity");
    puts("raw-mode passed");
    reset(); tty_flags = 0200 | 0040;
    ocm_file_mode(stdout, C_F_TEXT);
    insist(set_calls == 1 && written_flags == (0200 | 0010 | 0020), "text mode and preserved parity");
    puts("text-mode passed");
    reset(); get_error = ENOTTY;
    ocm_file_mode(stdout, C_F_RAW);
    insist(set_calls == 0, "regular-file mode has no tty write");
    puts("nonterminal-mode passed");
    reset(); get_error = EIO; allow_abort = 1;
    if (setjmp(failure) == 0) { ocm_file_mode(stdout, C_F_RAW); insist(0, "ioctl get error returned"); }
    insist(set_calls == 0 && diagnostic_errno == EIO, "get ioctl error diagnostic");
    puts("get-mode-error passed");
    reset(); set_error = EIO; allow_abort = 1;
    if (setjmp(failure) == 0) { ocm_file_mode(stdout, C_F_RAW); insist(0, "ioctl set error returned"); }
    insist(set_calls == 1 && diagnostic_errno == EIO, "set ioctl error diagnostic");
    puts("set-mode-error passed");
    return 0;
}
