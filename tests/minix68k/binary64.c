/* Emit exact binary64 results without depending on the floating formatter. */
#include <limits.h>
#include <unistd.h>

static volatile double left = -6.5;
static volatile double right = 3.0;

int main(void)
{
    double a = left;
    double b = right;
    double equal = left;
    double results[5];
    unsigned char record[41];
    unsigned short one = 1;
    int little_endian = *(const unsigned char*)&one == 1;
    int i, j;

    if (CHAR_BIT != 8 || sizeof(double) != 8)
        return 98;
    results[0] = a + b;
    results[1] = a - b;
    results[2] = a * b;
    results[3] = a / b;
    results[4] = -a;
    for (i = 0; i < 5; i++)
    {
        const unsigned char* bytes = (const unsigned char*)&results[i];
        for (j = 0; j < 8; j++)
            record[8 * i + j] = bytes[little_endian ? 7 - j : j];
    }
    record[40] = (a < b) | ((a > b) << 1) | ((a == equal) << 2);
    return write(1, record, sizeof(record)) == (int)sizeof(record) ? 0 : 99;
}
