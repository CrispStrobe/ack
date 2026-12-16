#include <string.h>

static unsigned char source[] = { 0x11, 0x80, 0, 0xfe, 0x45 };
static unsigned char target[] = { 0xee, 1, 2, 3, 0xef };

int main(int argc, char **argv)
{
    if (argc != 2 || strlen(argv[1]) != 3)
        return 20;
    if (memcpy(target + 1, source + 1, 3) != target + 1 ||
        target[0] != 0xee || target[4] != 0xef || target[3] != 0xfe)
        return 21;
    if (memcmp(source + 1, target + 1, 3) != 0 ||
        memcmp(source, target, 1) >= 0)
        return 22;
    if (memmove(target + 2, target + 1, 3) != target + 2 ||
        target[0] != 0xee || target[1] != 0x80 || target[2] != 0x80 ||
        target[3] != 0 || target[4] != 0xfe)
        return 23;
    return 0;
}
