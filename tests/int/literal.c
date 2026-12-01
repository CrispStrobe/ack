/* Expose the loaded binary64 bits independently of floating formatting. */
#include <unistd.h>

static union {
    double real;
    unsigned char bytes[8];
} value = {1.25};

int main(void)
{
    static const char digits[] = "0123456789abcdef";
    char output[17];
    int i;
    for (i = 0; i < 8; i++) {
        output[2 * i] = digits[value.bytes[i] >> 4];
        output[2 * i + 1] = digits[value.bytes[i] & 15];
    }
    output[16] = '\n';
    return write(1, output, sizeof(output)) != sizeof(output);
}
