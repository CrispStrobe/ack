/*
 * The console and the exit call for plat/mps2an385: the board's only channel
 * to the host is ARM semihosting (see semihost.s for the trampoline).
 *
 * Everything here is C, so the EM calling convention is the compiler's
 * business; the assembly side takes a single argument block.
 */

#include <stdio.h>
#include <unistd.h>

struct semihost_request
{
	int op;
	int a;
	int b;
	int c;
	int result;
};

extern void _semihost(struct semihost_request* request);
void write0(const char* string);

#define SYS_WRITE0		0x04

/* write(fd, buffer, count) -> count written
 *
 * One character per SYS_WRITE0 call: qemu's SYS_WRITE reports the bytes as
 * written but never reaches the console chardev (see semihost.s), and stdio is
 * unbuffered here, so printf already calls this once per character.  A NUL
 * byte is not written, which only matters for binary output on a board whose
 * console is a text channel.
 */
ssize_t write(int fd, const void* buffer, size_t count)
{
	const char* p = buffer;
	char text[2];
	size_t i;

	if ((fd < 0) || (fd > 2))
		fd = 2;			/* unknown descriptor: the debug console */

	text[1] = 0;
	for (i = 0; i < count; i++)
	{
		if (p[i] == 0)
			continue;
		text[0] = p[i];
		write0(text);
	}

	return count;
}

/* read(fd, buffer, count) -> 0: the test platform has no input device */
ssize_t read(int fd, void* buffer, size_t count)
{
	return 0;
}

void write0(const char* string)
{
	struct semihost_request r;

	r.op = SYS_WRITE0;
	r.a = (int) string;
	r.b = 0;
	r.c = 0;
	r.result = 0;
	_semihost(&r);
}
