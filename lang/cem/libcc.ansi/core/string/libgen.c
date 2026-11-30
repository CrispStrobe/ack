/*
 * libgen.c - POSIX basename and dirname
 */

#include <string.h>
#include <libgen.h>

char*
basename(char* path)
{
	size_t len;
	char* last;

	if (path == NULL || *path == '\0')
		return ".";
	len = strlen(path);
	while (len > 1 && path[len - 1] == '/')
		path[--len] = '\0';
	last = strrchr(path, '/');
	if (last == NULL)
		return path;
	if (last == path)
		return "/";
	return last + 1;
}

char*
dirname(char* path)
{
	size_t len;
	char* last;

	if (path == NULL || *path == '\0')
		return ".";
	len = strlen(path);
	while (len > 1 && path[len - 1] == '/')
		path[--len] = '\0';
	last = strrchr(path, '/');
	if (last == NULL)
		return ".";
	while (last > path && last[-1] == '/')
		last--;
	if (last == path)
		return "/";
	*last = '\0';
	return path;
}
