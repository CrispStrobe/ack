#include <stddef.h>

extern size_t console_length(const char *);
extern long w5_darwin_write(int, const void *, size_t);

int main(int argc, char **argv, char **envp)
{
    size_t length;

    if (argc != 2 || !envp || !envp[0])
        return 42;
    length = console_length(argv[1]);
    if (w5_darwin_write(1, argv[1], length) != (long)length)
        return 43;
    return 0;
}
