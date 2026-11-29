#include "test.h"

/* UTF-8 source bytes are accepted in comments and string literals.
 * é is C3 A9, ♣ is E2 99 A3. */

void _m_a_i_n(void)
{
    char s[] = "Aé♣";
    ASSERT((unsigned char)s[1] == 0xC3);
    ASSERT((unsigned char)s[2] == 0xA9);
    ASSERT((unsigned char)s[3] == 0xE2);
    ASSERT((unsigned char)s[4] == 0x99);
    ASSERT((unsigned char)s[5] == 0xA3);
    ASSERT(s[6] == 0);
    finished();
}
