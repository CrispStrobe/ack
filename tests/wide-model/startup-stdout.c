#include <unistd.h>

typedef char require_wide_write_abi[
    sizeof(int) == 4 && sizeof(void *) == 8 && sizeof(size_t) == 8 &&
        sizeof(ssize_t) == 8 ? 1 : -1];

int main(int argc, char **argv)
{
    if (argc == 3)
    {
        write(1, argv[1], 3);
        write(1, argv[2], 5);
    }
    return 19;
}