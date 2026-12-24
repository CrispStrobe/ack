/* Addresses of variables and parameters without a frame pointer, and names
 * of eight characters or more, which get no underscore */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

struct pair_of { int a, b; };

int counter_total;
long long wide_counter = 5;

void exchange_values(int *a, int *b) { int t = *a; *a = *b; *b = t; }

int sum_of_arguments(int n, ...)
{
	va_list ap;
	int s = 0;

	va_start(ap, n);
	while (n-- > 0)
		s = s * 3 + va_arg(ap, int);
	va_end(ap);
	return s;
}

int parameters(int a, int b, int c)
{
	exchange_values(&a, &c);
	exchange_values(&b, &c);
	return a * 100 + b * 10 + c;
}

int nested_calls(int a, int b)
{
	int x = a + 1, y = b + 2;

	exchange_values(&x, &y);
	return sum_of_arguments(4, x, sum_of_arguments(2, y, parameters(a, x, b)), y,
	    parameters(b, y, a));
}

int string_buffer(int n)
{
	char text[40];
	struct pair_of p;
	int i;

	sprintf(text, "%d-%s-%d", n, "abc", n * 7);
	p.a = strlen(text);
	p.b = 0;
	for (i = 0; text[i]; i++)
		p.b += text[i] * (i + 1);
	exchange_values(&p.a, &p.b);
	counter_total += p.a;
	wide_counter += p.b;
	return p.a - p.b;
}

int large_frame(int n)
{
	int table[300];
	char odd[7];
	int last = n, i;

	for (i = 0; i < 300; i++)
		table[i] = i * n;
	for (i = 0; i < 7; i++)
		odd[i] = i + n;
	exchange_values(&table[299], &last);
	exchange_values(&table[3], &table[250]);
	return table[299] * 7 + last + table[3] - table[250] + odd[6] + odd[n & 3];
}

int early_return(int n)
{
	int v = n, w = 3;

	if (n < 2)
		return n;
	exchange_values(&v, &w);
	if (v == 3 && w > 5)
		return sum_of_arguments(3, v, w, early_return(n - 2)) & 0xffff;
	return v * w;
}

int main(void)
{
	int i;

	for (i = 0; i < 5; i++)
		printf("%d %d %d %d %d %d\n", parameters(i, 2, 3), nested_calls(i, 9 - i),
		    string_buffer(i * 1001), large_frame(i), early_return(i * 4),
		    sum_of_arguments(i, 1, 2, 3, 4, 5));
	printf("%d %d %d\n", counter_total, (int)(wide_counter >> 32), (int)wide_counter);
	return 0;
}
