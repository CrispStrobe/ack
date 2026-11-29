#include "test.h"
#include <stddef.h>

/* Wide strings accept both octal/hex escapes and raw UTF-8 bytes.
 * ACK's wchar_t is one byte, so the UTF-8 bytes are preserved. */

void _m_a_i_n(void)
{
    wchar_t s[] = L"A\101\x42";
    ASSERT(s[0] == 'A');
    ASSERT(s[1] == 'A');
    ASSERT(s[2] == 'B');
    ASSERT(s[3] == 0);

    ASSERT(L'A' == 'A');
    ASSERT(L'\101' == 'A');
    ASSERT(L'\x42' == 'B');

    finished();
}
