#include <strings.h>

static char high[] = { (char)0x80, 'A', 0 };
static char higher[] = { (char)0xff, 'a', 0 };
static char folded[] = { (char)0x80, 'a', 0 };
static volatile size_t limit = 2;

int main(void)
{
    if (strcasecmp("AbZ09", "aBz09") || strcasecmp("A", "aa") >= 0)
        return 20;
    if (strcasecmp(high, higher) >= 0 || strcasecmp(higher, high) <= 0 ||
        strcasecmp(high, folded))
        return 21;
    if (strncasecmp("ABx", "aby", 0) || strncasecmp("ABx", "aby", limit) ||
        strncasecmp("ABx", "aby", 3) >= 0)
        return 22;
    if (strncasecmp(high, folded, limit) || strncasecmp(high, higher, limit) >= 0 ||
        strncasecmp("", "A", limit) >= 0 || strncasecmp("", "", limit))
        return 23;
    return 0;
}
