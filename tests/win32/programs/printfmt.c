#include <stdio.h>
#include <string.h>

/* Long, unsigned, character, string, width and precision conversions, and
 * the value of the return count. */

int main(void)
{
	char buf[16];
	int n;

	printf("%d %u %ld %lu\n", -1234, 4294967295u, 123456789L, 305419896UL);
	printf("%x %X %o %c %s\n", 255, 255, 8, 'A', "str");
	printf("[%5d][%-5d][%05d][%5s][%-5s]\n", 42, 42, 42, "ab", "ab");
	printf("[%.3s][%8.3s]\n", "abcdef", "abcdef");
	n = printf("counted\n");
	printf("that line had %d characters\n", n);
	strcpy(buf, "0123456789");
	printf("buf=%s\n", buf);
	return 0;
}
