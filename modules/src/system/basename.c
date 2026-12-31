/*  Copyright (c) 2019. See the file License in
 *  the root directory for more information.
 *
 *  Contains path related utilities.
 */
#include <string.h>
#include "system.h"

void sys_basename(const char *str, char *dst)
{
	const char *end;
	const char *start;
	size_t len;

	if ((str == NULL) || (*str == '\0'))
	{
		dst[0] = '.';
		dst[1] = '\0';
		return;
	}

	end = str + strlen(str) - 1;
	while (end > str && (*end == '/' || *end == '\\'))
		end--;

	if (end == str && (*end == '/' || *end == '\\'))
	{
		dst[0] = *end;
		dst[1] = '\0';
		return;
	}

	/* Only a volume specification */
	if (*end == ':')
	{
		len = (size_t)(end - str) + 1;
		memcpy(dst, str, len);
		dst[len] = '\0';
		return;
	}

	/* Do a reverse search. */
	start = end;
	while (start > str && start[-1] != '/' && start[-1] != '\\' && start[-1] != ':')
		start--;

	len = (size_t)(end - start) + 1;
	memcpy(dst, start, len);
	dst[len] = '\0';
}



