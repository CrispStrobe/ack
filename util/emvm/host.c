/* Host runner for emvm: runs an em22 e.out image.
 *
 *   emvm [-t] image.out
 *
 * Bytes the program writes to fd 1 or 2 go to stdout, unchanged; with -t,
 * each is printed as "OUT 00 xx" instead, the trace format of the
 * z80bench runner. stdin feeds fd 0. The exit status is the program's;
 * a trap or VM failure is reported on stderr with exit status 2.
 *
 * The optional EMVM_HOST_IO build retains distinct stdout/stderr and adds
 * real host files, pipes, nonblocking status, a clock and terminal controls.
 * The ordinary build and embedded UART interface remain independent. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "emvm.h"
#ifdef EMVM_HOST_IO
#include "emvm_hostio.h"
#endif

static unsigned char* image;
static long image_size;
static int trace;

uint8_t em_image(uint16_t i)
{
	return (i < image_size) ? image[i] : 0;
}

void em_putc(uint8_t c)
{
	if (trace)
		printf("OUT 00 %02x\n", c);
	else
		putchar(c);
}

int em_getc(void)
{
	int c = getchar();
	return (c == EOF) ? -1 : c;
}

int main(int argc, char* argv[])
{
	FILE* f;
	int status;

	if (argc == 3 && strcmp(argv[1], "-t") == 0)
	{
		trace = 1;
		argv++;
		argc--;
	}
	if (argc != 2)
	{
		fprintf(stderr, "usage: emvm [-t] image.out\n");
		return 64;
	}
	f = fopen(argv[1], "rb");
	if (!f)
	{
		perror(argv[1]);
		return 64;
	}
	image = malloc(65536);
	image_size = fread(image, 1, 65536, f);
	fclose(f);

#ifdef EMVM_HOST_IO
	emvm_host_begin(trace);
#endif
	status = emvm_run();
#ifdef EMVM_HOST_IO
	emvm_host_end();
#endif
	fflush(stdout);
	if (emvm_bad_mon)
		fprintf(stderr, "emvm: unsupported monitor call %u\n", emvm_bad_mon);
	if (status >= 256)
	{
		if (status < 512)
			fprintf(stderr, "emvm: trap %d", status - 256);
		else
			fprintf(stderr, "emvm: failure %d", status);
		fprintf(stderr, " at pc %u, op %u\n", emvm_fault_pc, emvm_fault_op);
		return 2;
	}
	return status & 0xff;
}
