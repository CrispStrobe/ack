#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void)
{
	const char* path = "ACK file removal test.tmp";
	int fd = creat(path, 0600);

	if (fd < 0 || close(fd) != 0)
		return 1;
	if (unlink(path) != 0)
		return 2;
	fd = open(path, O_RDONLY);
	if (fd >= 0)
	{
		close(fd);
		return 3;
	}
	errno = 0;
	if (unlink(path) != -1 || errno != ENOENT)
		return 4;
	puts("file removal ok");
	return 0;
}
