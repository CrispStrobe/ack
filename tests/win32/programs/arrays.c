#include <stdio.h>
#include <string.h>

static int sum(int *a, int n)
{
	int i, s;

	s = 0;
	for (i = 0; i < n; i++)
		s += a[i];
	return s;
}

int main(void)
{
	int a[10];
	int m[3][4];
	char s[32];
	int i, j;

	for (i = 0; i < 10; i++)
		a[i] = i * i + 1;
	printf("a[0]=%d a[9]=%d sum=%d\n", a[0], a[9], sum(a, 10));

	for (i = 0; i < 3; i++)
		for (j = 0; j < 4; j++)
			m[i][j] = i * 10 + j;
	printf("m[0][0]=%d m[1][2]=%d m[2][3]=%d\n", m[0][0], m[1][2], m[2][3]);

	strcpy(s, "hello");
	strcat(s, " array");
	printf("s=%s len=%d\n", s, (int) strlen(s));
	printf("s reversed=%c%c%c%c%c%c%c%c%c\n", s[10], s[9], s[8], s[7], s[6], s[5], s[4],
	    s[3], s[2]);
	return 0;
}
