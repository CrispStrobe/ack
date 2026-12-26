/* The old value of a variable must not be taken for the new one, and a register
 * that has an argument must not be used for something else. */
extern int printf(const char *, ...);

int g = 7;

void use(int *p)
{
}

void show(int a, int b)
{
	printf("%d %d\n", a, b);
}

void steps(void)
{
	int i = 9, k;

	use(&i);
	k = i--;
	show(k, i);
	k = i++;
	show(k, i);
	for (i = 4; i--; )
		show(i % 3, i);
	k = g--;
	show(k, g);
	k = g++;
	show(k, g);
}

/* The top bit of a short is not the sign of the int. */
int half(unsigned short a)
{
	return a / 2;
}

int quarter(unsigned char *p)
{
	return *p / 4;
}

int main(void)
{
	unsigned char c = 200;

	steps();
	show(half(65535), quarter(&c));
	return 0;
}
