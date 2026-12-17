/* Exercise worker host I/O and a native read with the pipe open. */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int write_at(int fd, long offset, char value)
{
    return lseek(fd, offset, SEEK_SET) == offset && write(fd, &value, 1) == 1;
}

static int file_storage(const char *mode)
{
    const long half = 3L * 1024 * 1024;
    const long limit = 5L * 1024 * 1024;
    int first, second;

    if (strcmp(mode, "file-count") == 0)
    {
        first = creat("new.bin", 0600);
        if (first < 0 || close(first) != 0)
            return 8;
    }
    else if (strcmp(mode, "file-image") == 0)
    {
        first = creat("program.out", 0600);
        if (first < 0 || close(first) != 0)
            return 9;
    }
    else
    {
        first = creat("large.bin", 0600);
        if (first < 0)
            return 9;
        if (strcmp(mode, "file-overflow") == 0)
        {
            if (!write_at(first, limit, 'X') || close(first) != 0)
                return 10;
        }
        else if (strcmp(mode, "file-overwrite") == 0)
        {
            if (!write_at(first, limit - 4096 - 1, 'A') || !write_at(first, 0, 'B') || close(first) != 0)
                return 11;
        }
        else
        {
            if (!write_at(first, half - 1, 'A'))
                return 12;
            if (strcmp(mode, "file-truncated") == 0)
            {
                if (close(first) != 0 || (first = creat("large.bin", 0600)) < 0 || close(first) != 0)
                    return 13;
            }
            else
            {
                int alias = dup(first);
                if (alias < 0 || close(first) != 0 || unlink("large.bin") != 0 ||
                    (strcmp(mode, "file-released") == 0 && close(alias) != 0))
                    return 14;
            }
            second = creat("remaining.bin", 0600);
            if (second < 0 || !write_at(second, half - 1, 'C') || close(second) != 0)
                return 14;
        }
    }
    return puts("done") == EOF ? 15 : 0;
}

int main(int argc, char **argv)
{
    static const unsigned char tail[] = {0, 0xe9, 0xff};
    int i;
    fputs("ready\n", stdout);
    fflush(stdout);
    if (argc == 1)
        return 0;
    if (strncmp(argv[1], "file-", 5) == 0)
        return file_storage(argv[1]);
    if (argv[1][0] == 'r')
    {
        int byte = getchar();
        if (byte == EOF)
            return ferror(stdin) ? 5 : 4;
        return putchar(byte) == EOF ? 5 : 0;
    }
    if (argv[1][0] == 'b')
    {
        for (i = 0; i < 30; ++i)
            fputs("prelude\n", stdout);
        fputs("ready-after-burst\npartial", stdout);
        fflush(stdout);
        for (;;) {}
    }
    if (argv[1][0] == 's')
        for (;;) {}
    for (i = 0; i < 9000; ++i)
        putchar('\n');
    fwrite(tail, 1, sizeof(tail), stdout);
    fputs("diagnostic", stderr);
    return 7;
}
