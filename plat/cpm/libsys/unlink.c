#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include <cpm.h>
#include "cpmsys.h"

int unlink(const char* path)
{
	FCB fcb;
	uint8_t user = cpm_parse_filename(&fcb, path);
	uint8_t olduser = cpm_get_user();
	int result;

	cpm_set_user(user);
	result = cpm_delete_file(&fcb);
	cpm_set_user(olduser);
	if (result == 0xff)
	{
		errno = ENOENT;
		return -1;
	}
	return 0;
}
