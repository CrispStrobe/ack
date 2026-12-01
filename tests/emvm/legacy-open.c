/* Plain two-argument open must retain MON5 on the compact target. */
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void)
{
    char byte;
    int fd = open("legacy-input.bin", O_RDONLY);
    if (fd < 0 || read(fd, &byte, 1) != 1 || byte != 'Q' || close(fd) != 0)
        return 71;
    puts("legacy open: ok");
    return 0;
}
