/* An initialized aggregate following one word need not start on an eight-byte
 * boundary. MCG must preserve the frontend's field offsets within it, including
 * the padding before and after doubles and the stride between array elements.
 */
#include <stdio.h>

int prefix = 7;
struct entry {
    int tag;
    double value;
    int tail;
} entries[2] = {
    {11, 1.25, 13},
    {17, 2.5, 19}
};
int suffix = 23;

int main(void)
{
    if (prefix != 7 || entries[0].tag != 11 || entries[0].value != 1.25 ||
        entries[0].tail != 13 || entries[1].tag != 17 ||
        entries[1].value != 2.5 || entries[1].tail != 19 || suffix != 23)
        return 1;

    entries[0].value = 3.75;
    entries[1].value = 4.5;
    if (entries[0].value != 3.75 || entries[1].value != 4.5 ||
        entries[0].tag != 11 || entries[0].tail != 13 ||
        entries[1].tag != 17 || entries[1].tail != 19 ||
        prefix != 7 || suffix != 23)
        return 2;

    puts("ACK MIPS aggregate layout ok");
    return 0;
}
