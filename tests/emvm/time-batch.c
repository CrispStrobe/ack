/* Time batches of compact VM calls. Each invocation loads one image once.
 * No coverage instrumentation, disk I/O or process startup inside the timer. */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "emvm.h"

static uint8_t image[65536];
static char output[32];
static size_t used;
static int unexpected_io;

uint8_t em_image(uint16_t i)
{
	return image[i];
}

void em_putc(uint8_t c)
{
	if (used < sizeof(output))
		output[used++] = c;
	else
		unexpected_io = 1;
}

int em_getc(void)
{
	unexpected_io = 1;
	return -1;
}

static long long now_ns(void)
{
	struct timespec ts;
	if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts) != 0)
	{
		perror("clock_gettime");
		exit(2);
	}
	return 1000000000LL * ts.tv_sec + ts.tv_nsec;
}

int main(int argc, char** argv)
{
	FILE* f;
	long long start = 0;
	size_t expected;
	int i;

	if (argc != 3)
		return 2;
	f = fopen(argv[1], "rb");
	if (!f)
		return 2;
	if (!fread(image, 1, sizeof(image), f) || getc(f) != EOF || ferror(f))
	{
		fclose(f);
		return 2;
	}
	fclose(f);
	expected = strlen(argv[2]);

	/* One untimed warmup, then a batch of complete executions. */
	for (i = -1; i < BATCH_SIZE; i++)
	{
		if (i == 0)
			start = now_ns();
		used = 0;
		if (emvm_run() != 0 || emvm_bad_mon || unexpected_io || used != expected
		    || memcmp(output, argv[2], used) != 0)
		{
			fprintf(stderr, "incorrect VM result for %s on run %d\n", argv[1], i);
			return 1;
		}
	}
	printf("%lld\n", now_ns() - start);
	return 0;
}
