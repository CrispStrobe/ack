/* write(fd, buffer, count): descriptors 1 and 2 are UART0. Bytes are sent
 * unchanged, so '\n' does not become "\r\n". */

#include <errno.h>
#include <unistd.h>

extern void avr_putc(int c);

ssize_t write(int fd, const void* buffer, size_t count)
{
	const char* p = buffer;
	size_t i;

	if (fd != 1 && fd != 2)
	{
		errno = EBADF;
		return -1;
	}
	for (i = 0; i < count; i++)
		avr_putc(p[i]);
	return count;
}
