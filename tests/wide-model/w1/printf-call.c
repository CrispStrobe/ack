#include <stdio.h>

const char w1_printf_format[] = "%d %s %d\n";
const char w1_printf_bytes[] = "wide";

int main(void)
{
    return printf(w1_printf_format, 137, w1_printf_bytes, 42);
}