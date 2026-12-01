#include <dirent.h>
#include <termios.h>

int main(void)
{
	DIR *dir;
	struct dirent *entry;
	struct termios t;

	dir = opendir("/tmp");
	if (dir != NULL) {
		while ((entry = readdir(dir)) != NULL)
			(void)entry->d_name;
		closedir(dir);
	}

	(void)tcgetattr(0, &t);
	t.c_lflag &= ~ECHO;
	(void)tcsetattr(0, TCSANOW, &t);
	return 0;
}
