/* Installed SDK: startup, printf, string and integer routines, and the exit
 * path. Returning from main must run the atexit function. */

#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int initialized = 0x1234;
int cleared;
static const char* const names[] = {"flash", "sram"};

static int compare(const void* a, const void* b)
{
	return *(const int*)a - *(const int*)b;
}

static void done(void)
{
	puts("bye");
}

int main(int argc, char* argv[])
{
	char text[24];
	int numbers[4];

	if (initialized != 0x1234)
		return 1;
	if (cleared != 0)
		return 2;
	if (argc != 0 || argv != NULL)
		return 3;
	if (atexit(done))
		return 4;

	printf("%s %d %u %lx\n", names[1], -123, 40000U, 0x12345678L);
	sprintf(text, "%05d|%-4s|%c", 42, "ab", 'z');
	puts(text);

	numbers[0] = 300;
	numbers[1] = -7;
	numbers[2] = atoi("12");
	numbers[3] = (int)strtol("0x10", NULL, 0);
	qsort(numbers, 4, sizeof(int), compare);
	if (numbers[0] != -7 || numbers[1] != 12 || numbers[2] != 16 || numbers[3] != 300)
		return 5;
	if (strlen(names[0]) != 5 || strcmp(names[0], names[1]) >= 0 || toupper('q') != 'Q')
		return 6;
	if (write(5, text, 1) != -1 || errno != EBADF)
		return 7;
	return 42;
}
