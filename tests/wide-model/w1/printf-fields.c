#include <stdio.h>

extern const char* w1_message(void);
extern int w1_write(const char*, int);

const char w1_printf_format[] = "%05d %.2s %hd\n";
const char w1_printf_bytes[] = "wide";

int main(void)
{
	if (w1_write(w1_message(), 12) != 12)
		return 90;
	return printf(w1_printf_format, -137, w1_printf_bytes, 65535);
}