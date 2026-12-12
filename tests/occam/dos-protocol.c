/* Run under a real DOS API provider. BIOS keyboard injection makes the
 * incomplete-line/readiness checks deterministic without host key timing. */
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "libsys.h"
#include "ocm_chan.h"
#include "unixio.h"
#include "dos.h"

int dos_test_key(int key);
#if _EM_WSIZE == 4
int dos_test_creat(const char *path, unsigned attributes, unsigned incoming_cx);
#endif

static void check_at(int yes, int source_line)
{
    if (!yes) {
        puts("dos-occam protocol FAILED");
        printf("check at line %d\n", source_line);
        exit(1);
    }
}
#define check(condition) check_at((condition), __LINE__)

static void key(int scan_ascii)
{
    check(dos_test_key(scan_ascii) == 0);
}

int main(void)
{
    chan channels[3];
    FILE *disk, *console, *null;
    int info, changed, stdout_mode, i;
    static unsigned char bytes[] = {0, 255, 'A', '\n', 26, '\r', 'Z'};

#ifdef EXPECT_BAD_LAYOUT
    check(sizeof(chan) == 1);
#endif
    check(sizeof(chan) == sizeof(int) + sizeof(long));
    check(offsetof(chan, c.val) == sizeof(int));
    check((char *)&channels[1] - (char *)&channels[0] == sizeof(chan));
    c_init(channels, 3);
    for (i = 0; i < 3; ++i) {
        check(channels[i].type == C_T_CHAN && channels[i].c.synch == C_S_FREE);
        channels[i].c.val = 65536L + i;
    }
    for (i = 0; i < 3; ++i) check(channels[i].c.val == 65536L + i);
    errno = 0;
    check(ocm_dos_getinfo(32760) == -1 && errno == EBADF);
    errno = 0;
    check(ocm_dos_ready(32760) == -1 && errno == EBADF);
    errno = 0;
    check(ocm_dos_setinfo(32760, 0) == -1 && errno == EBADF);

#if _EM_WSIZE == 4
    /* DOSBox-X refuses directory attributes (0x10) for a regular file.
     * Only the stack argument should affect the result of INT 21h/3Ch. */
    i = dos_test_creat("CREATE.BIN", 0, 0x10);
    check(i >= 0);
    check(close(i) == 0 && _sys_exists("CREATE.BIN"));
    check(dos_test_creat("INVALID.BIN", 0x10, 0) == -1);
    check(!_sys_exists("INVALID.BIN"));
#endif

    disk = fopen("BYTES.BIN", "wb");
    check(disk != NULL);
    check(_sys_getmode(fileno(disk)) == O_BINARY);
    check(fwrite(bytes, 1, sizeof(bytes), disk) == sizeof(bytes));
    check(fclose(disk) == 0);
    disk = fopen("TEXT.TXT", "w");
    check(disk != NULL);
    check(fwrite("a\nb\nc", 1, 5, disk) == 5);
    check(fclose(disk) == 0); /* write must count every translated chunk. */
    disk = fopen("TEXT.TXT", "rb");
    check(disk != NULL);
    {
        static char text[] = "a\r\nb\r\nc";
        for (i = 0; i < sizeof(text) - 1; ++i)
            check(ocm_getc_nowait(disk) == text[i]);
        check(ocm_getc_nowait(disk) == EOF);
    }
    check(fclose(disk) == 0);
    disk = fopen("BYTES.BIN", "rb");
    check(disk != NULL);
    check((ocm_dos_getinfo(fileno(disk)) & 0x80) == 0);
    check(ocm_dos_ready(fileno(disk)) == 255);
    check(ocm_getc_nowait(disk) == bytes[0]);
    /* libc has read ahead to physical EOF. Buffered bytes remain readable. */
    check(ocm_dos_ready(fileno(disk)) == 0);
    ocm_file_mode(disk, C_F_TEXT);
    check(_sys_getmode(fileno(disk)) == O_BINARY);
    for (i = 1; i < sizeof(bytes); ++i) check(ocm_getc_nowait(disk) == bytes[i]);
    check(ocm_getc_nowait(disk) == EOF && feof(disk));
    check(ocm_getc_nowait(disk) == EOF);
    check(fclose(disk) == 0);
    null = fopen("NUL", "r");
    check(null != NULL && ocm_getc_nowait(null) == EOF && feof(null));
    check(fclose(null) == 0);

    console = fopen("CON", "r+");
    check(console != NULL);
    info = ocm_dos_getinfo(fileno(console));
    check((info & 0x83) == 0x83);
    stdout_mode = _sys_getmode(1); /* Test runner redirects stdout to a file. */
    ocm_file_mode(console, C_F_RAW);
    changed = ocm_dos_getinfo(fileno(console));
    check((changed & 0xff) == ((info | 0x20) & 0xff));
    check(_sys_getmode(1) == stdout_mode);
    check((ocm_dos_getinfo(0) & 0x20) != 0);
    /* Set-info must zero DH even when the caller supplied high attribute bits. */
    check(ocm_dos_setinfo(fileno(console), changed | 0xab00) == 0);
    check(ocm_dos_ready(fileno(console)) == 0);
    check(ocm_getc_nowait(console) == OCM_NOT_READY && !feof(console));
    key(0x1e41);
    check(ocm_dos_ready(fileno(console)) == 255);
    check(ocm_getc_nowait(console) == 'A');
    key(0x2c1a);
    check(ocm_getc_nowait(console) == 26 && !feof(console));
    key(0x20ff);
    check(ocm_getc_nowait(console) == 255);

    ocm_file_mode(console, C_F_TEXT);
    check((ocm_dos_getinfo(fileno(console)) & 0x20) == 0);
    check((ocm_dos_getinfo(0) & 0x20) == 0);
    key(0x1e41);
    check(ocm_getc_nowait(console) == OCM_NOT_READY && !feof(console));
    check(ocm_getc_nowait(console) == OCM_NOT_READY);
    check((ocm_dos_getinfo(fileno(console)) & 0x20) == 0);
    key(0x0e08);
    check(ocm_getc_nowait(console) == OCM_NOT_READY);
    key(0x3042);
    check(ocm_getc_nowait(console) == OCM_NOT_READY);
    key(0x1c0d);
    check(ocm_getc_nowait(console) == 'B');
    check(ocm_getc_nowait(console) == '\n');
    check(ocm_getc_nowait(console) == OCM_NOT_READY);

    /* Switching to RAW must not lose a partially collected TEXT line. */
    key(0x2e43);
    check(ocm_getc_nowait(console) == OCM_NOT_READY);
    ocm_file_mode(console, C_F_RAW);
    check(ocm_getc_nowait(console) == 'C');
    check(ocm_getc_nowait(console) == OCM_NOT_READY);
    ocm_file_mode(console, C_F_TEXT);
    check(ocm_dos_setinfo(fileno(console), info) == 0);
    check(fclose(console) == 0);
    puts("dos-occam protocol passed");
    return 0;
}
