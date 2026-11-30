/* CP/M runner and target-descriptor regressions exposed by language shutdown. */
#include <cpm.h>
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "cpmsys.h"

static FCB fcb;
static FCB before;
static unsigned char buffer[128];
static unsigned char expected[128];
static int failure;

static void check(int condition, int number)
{
    if (!condition && !failure)
        failure = number;
}

static void number(int value)
{
    if (value >= 10)
        number(value / 10);
    cpm_conout('0' + value % 10);
}

static void absent(int invalid_drive)
{
    cpm_parse_filename(&fcb, "ACKNONE.TMP");
    if (invalid_drive)
        fcb.dr = 255;
    fcb.ex = 2;
    fcb.rc = 17;
    fcb.cr = 9;
    fcb.r[0] = 9;
    fcb.r[1] = 1;
    fcb.r[2] = 0;
    memcpy(&before, &fcb, sizeof(fcb));
    memset(buffer, 0x5a, sizeof(buffer));
    memset(expected, 0x5a, sizeof(expected));
    cpm_set_dma(buffer);
}

static void missing_file(int mode)
{
    absent(0);
    switch (mode)
    {
        case 1: check(cpm_close_file(&fcb) == 0xff, 1); break;
        case 2: check(cpm_read_sequential(&fcb) == 0xff, 2); break;
        case 3: check(cpm_write_sequential(&fcb) == 0xff, 3); break;
        case 4: check(cpm_read_random(&fcb) == 0xff, 4); break;
        case 5: check(cpm_write_random(&fcb) == 0xff, 5); break;
        case 6: cpm_seek_to_end(&fcb); break;
    }
    check(memcmp(&before, &fcb, sizeof(fcb)) == 0, 7);
    check(memcmp(buffer, expected, sizeof(buffer)) == 0, 8);
}

static void invalid_drive(void)
{
    absent(1);
    check(cpm_open_file(&fcb) == 0xff, 10);
    check(cpm_make_file(&fcb) == 0xff, 11);
    check(cpm_close_file(&fcb) == 0xff, 12);
    check(cpm_read_sequential(&fcb) == 0xff, 13);
    check(cpm_write_sequential(&fcb) == 0xff, 14);
    check(cpm_read_random(&fcb) == 0xff, 15);
    check(cpm_write_random(&fcb) == 0xff, 16);
    cpm_seek_to_end(&fcb);
    check(memcmp(&before, &fcb, sizeof(fcb)) == 0, 17);
    check(memcmp(buffer, expected, sizeof(buffer)) == 0, 18);
}

static void disk_roundtrip(void)
{
    int i;
    cpm_parse_filename(&fcb, "ACKFILE.TMP");
    cpm_delete_file(&fcb);
    check(cpm_make_file(&fcb) != 0xff, 20);
    for (i = 0; i < sizeof(buffer); i++)
        expected[i] = buffer[i] = i ^ 0x35;
    cpm_set_dma(buffer);
    check(cpm_write_sequential(&fcb) == 0, 21);
    check(cpm_close_file(&fcb) != 0xff, 22);
    cpm_parse_filename(&fcb, "ACKFILE.TMP");
    check(cpm_open_file(&fcb) != 0xff, 23);
    memset(buffer, 0, sizeof(buffer));
    check(cpm_read_sequential(&fcb) == 0, 24);
    check(memcmp(buffer, expected, sizeof(buffer)) == 0, 25);
    check(cpm_read_sequential(&fcb) == 1, 26);
    for (i = 0; i < sizeof(buffer); i++)
        expected[i] = buffer[i] = i ^ 0xa5;
    fcb.r[0] = fcb.r[1] = fcb.r[2] = 0;
    check(cpm_write_random(&fcb) == 0, 27);
    memset(buffer, 0, sizeof(buffer));
    check(cpm_read_random(&fcb) == 0, 28);
    check(memcmp(buffer, expected, sizeof(buffer)) == 0, 29);
    cpm_seek_to_end(&fcb);
    check(fcb.r[0] == 1 && fcb.r[1] == 0 && fcb.r[2] == 0, 30);
    check(cpm_close_file(&fcb) != 0xff, 31);
    check(cpm_delete_file(&fcb) != 0xff, 32);
}

static void descriptors(void)
{
    int fd;
    errno = 0;
    check(close(-1) == -1 && errno == EBADF, 40);
    errno = 0;
    check(close(NUM_FILE_DESCRIPTORS) == -1 && errno == EBADF, 41);
    errno = 0;
    check(close(NUM_FILE_DESCRIPTORS - 1) == -1 && errno == EBADF, 42);
    fd = open("ACKFD.TMP", O_CREAT | O_TRUNC | O_RDWR);
    check(fd >= 3 && fd < NUM_FILE_DESCRIPTORS, 43);
    if (fd >= 0)
    {
        memset(expected, 0x6d, sizeof(expected));
        check(write(fd, expected, sizeof(expected)) == sizeof(expected), 44);
        check(close(fd) == 0, 45);
        errno = 0;
        check(close(fd) == -1 && errno == EBADF, 46);
        fd = open("ACKFD.TMP", O_RDONLY);
        check(fd >= 3, 47);
        if (fd >= 0)
        {
            memset(buffer, 0, sizeof(buffer));
            check(read(fd, buffer, sizeof(buffer)) == sizeof(buffer), 48);
            check(memcmp(buffer, expected, sizeof(buffer)) == 0, 49);
            check(close(fd) == 0, 50);
        }
        cpm_parse_filename(&fcb, "ACKFD.TMP");
        check(cpm_delete_file(&fcb) != 0xff, 51);
    }
    check(close(0) == 0, 52);
    check(close(2) == 0, 53);
    check(close(1) == 0, 54);
    errno = 0;
    check(close(1) == -1 && errno == EBADF, 55);
}

int main(int argc, char** argv)
{
    int mode = argc == 2 ? atoi(argv[1]) : 0;
    if (mode >= 1 && mode <= 6)
        missing_file(mode);
    else if (mode == 7)
        invalid_drive();
    else if (mode == 8)
        disk_roundtrip();
    else if (mode == 9)
        descriptors();
    else
        failure = 99;
    /* Direct BDOS output still works after the C console descriptors close. */
    cpm_printstring0("CP/M file control ");
    number(mode);
    if (failure)
    {
        cpm_printstring0(" failed check ");
        number(failure);
    }
    else
        cpm_printstring0(" passed");
    cpm_printstring0("\r\n");
    return failure ? 1 : 0;
}
