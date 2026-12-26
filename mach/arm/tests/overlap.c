/* A double and a float take turns in one register on PowerPC. The double is
 * still to be passed when the float is put there. */
extern int printf(const char *, ...);

double gd = 2.5;

void show(float a, float b, double c, double d, int *e, float f)
{
	printf("%d %d %d %d %d %d\n", (int)(a * 4), (int)(b * 4), (int)(c * 4),
	    (int)(d * 4), *e, (int)(f * 4));
}

void turns(int x)
{
	int w[3];
	char c = x;

	w[2] = 7;
	if (x)
		show(gd, gd, -3.25, (double)c, &w[2], (double)c);
}

int main(void)
{
	turns(1);
	turns(50);
	return 0;
}
