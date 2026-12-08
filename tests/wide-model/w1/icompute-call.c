/* Exercise the actual ACK formatter dependency without the format parser. */
extern char* _i_compute(unsigned long, int, char*, int);
extern int w1_write(const char*, int);

char w1_digits[24];

int main(void)
{
	char* end = _i_compute(137, 10, w1_digits, 1);
	end = _i_compute(0xf123456789abcdefUL, 16, end, 1);
	end = _i_compute(0, 10, end, 3);
	if (end != w1_digits + 22)
		return 91;
	return w1_write(w1_digits, 22);
}