#include <stdlib.h>
#include <string.h>

static char buf[16];
static char bytes[] = { (char)0x80, 'A', (char)0x80, 0, 'X' };
static char tokens[] = ",,one;two,,three;";

int main(void)
{
    char *copy;
    if (memset(buf, 0x1ff, sizeof(buf)) != buf || (unsigned char)buf[15] != 0xff)
        return 20;
    if (memchr(bytes, 0x180, 5) != bytes || memchr(bytes, 'X', 4) ||
        memchr(bytes, 'X', 5) != bytes + 4 || memchr(bytes, 0x80, 0))
        return 21;
    if (strchr(bytes, 0x80) != bytes || strrchr(bytes, 0x80) != bytes + 2 ||
        strchr(bytes, 0) != bytes + 3 || strrchr(bytes, 0) != bytes + 3 ||
        strchr(bytes, 'X') || strrchr(bytes, 'X'))
        return 22;
    if (strcpy(buf, "ab") != buf || strcat(buf, "cd") != buf ||
        strncat(buf, "efghi", 2) != buf || strncat(buf, "!", 0) != buf ||
        strcmp(buf, "abcdef") || (unsigned char)buf[7] != 0xff || strcmp(bytes, "z") <= 0)
        return 23;
    if (strncpy(buf, "q", 3) != buf || memcmp(buf, "q\0\0", 3) || buf[3] != 'd')
        return 24;
    if (strncpy(buf, "xyzz", 2) != buf || memcmp(buf, "xy\0", 3))
        return 25;
    if (strspn(tokens, ",") != 2 || strcspn(tokens + 2, ";,") != 3 ||
        strpbrk(tokens + 2, ";,") != tokens + 5 || strstr(tokens, "two") != tokens + 6 ||
        strstr(tokens, "") != tokens || strstr(tokens, "four"))
        return 26;
    if (strtok(tokens, ",;") != tokens + 2 || strcmp(tokens + 2, "one") ||
        strtok(NULL, ",;") != tokens + 6 || strcmp(tokens + 6, "two") ||
        strtok(NULL, ",;") != tokens + 11 || strcmp(tokens + 11, "three") || strtok(NULL, ",;"))
        return 27;
    copy = strdup(bytes);
    if (!copy || copy == bytes || memcmp(copy, bytes, 4))
        return 28;
    copy[0] = 'Z';
    if ((unsigned char)bytes[0] != 0x80)
        return 29;
    free(copy);
    return 0;
}
