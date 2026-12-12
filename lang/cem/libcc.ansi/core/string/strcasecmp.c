#include <ctype.h>
#include <strings.h>

int strcasecmp(const char *left, const char *right)
{
    int l, r;
    do {
        l = tolower((unsigned char)*left++);
        r = tolower((unsigned char)*right++);
    } while (l == r && l != 0);
    return l - r;
}
