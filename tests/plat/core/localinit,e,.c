#include "test.h"
#include <string.h>

/* Locals initialised from data whose size is not a word multiple:
 * the words and the odd bytes after them must all arrive, and the
 * neighbouring locals must keep their values. */

void _m_a_i_n(void)
{
    char before = 1;
    char s3[] = "ab";
    char s5[] = "abcd";
    char s6[] = "abcde";
    char s7[] = "abcdef";
    char s9[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9 };
    char k7[7] = "xyz";
    char after = 2;

    ASSERT(strcmp(s3, "ab") == 0);
    ASSERT(strcmp(s5, "abcd") == 0);
    ASSERT(strcmp(s6, "abcde") == 0);
    ASSERT(strcmp(s7, "abcdef") == 0);
    ASSERT(s9[0] == 1 && s9[7] == 8 && s9[8] == 9);
    ASSERT(strcmp(k7, "xyz") == 0 && k7[3] == 0 && k7[6] == 0);
    ASSERT(before == 1 && after == 2);

    finished();
}
