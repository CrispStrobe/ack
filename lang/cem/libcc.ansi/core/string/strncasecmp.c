#include <ctype.h>
#include <strings.h>

int strncasecmp(const char *left, const char *right, size_t count)
{
    while (count != 0) {
        int l = tolower((unsigned char)*left++);
        int r = tolower((unsigned char)*right++);
        if (l != r || l == 0)
            return l - r;
        --count;
    }
    return 0;
}
