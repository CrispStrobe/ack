/* Check the target storage of adjacent signed and unsigned 32-bit constants. */
#include <unistd.h>

static const long signed_values[] = {-2147483647L - 1L, 0x12345678L};
static const unsigned long unsigned_values[] = {0xffffffffUL, 0x80000000UL};

int main(void)
{
    if (write(1, signed_values, sizeof(signed_values)) != sizeof(signed_values))
        return 1;
    if (write(1, unsigned_values, sizeof(unsigned_values)) != sizeof(unsigned_values))
        return 2;
    return 0;
}
