/* $Source$
 * $State$
 * $Revision$
 */

#include <stdlib.h>
#include "win32.h"

/*
 * Turn the Windows command line into what a C main() expects.
 *
 * The loader does not pass argc/argv on the stack, so boot.s calls this
 * before __m_a_i_n.  GetCommandLineA() returns the command line as one
 * string, including the program name; we copy it somewhere writable (the
 * original lives in the process environment block) and split it there.
 *
 * The split follows the Windows rules as far as they matter for a console
 * program: arguments are separated by spaces and tabs, and double quotes
 * group an argument that contains spaces.  Backslash quoting is not
 * implemented.
 *
 * There is no environment: envp is NULL, so getenv() returns NULL.  Say so in
 * the README rather than quietly returning an empty environment.
 */

#define MAX_CMDLINE 4096
#define MAX_ARGS 128

struct for_main
{
	int argc;
	char** argv;
	char** envp;
};

static char cmdline[MAX_CMDLINE];
static char* argv[MAX_ARGS + 1];
static struct for_main for_main;

struct for_main* _sys_initmain(void)
{
	char* src;
	char* dst;
	char* p;
	int n;

	src = k32_GetCommandLineA();
	dst = cmdline;
	if (src != NULL)
	{
		while (*src != '\0' && dst < &cmdline[MAX_CMDLINE - 1])
			*dst++ = *src++;
	}
	*dst = '\0';

	p = cmdline;
	n = 0;
	while (*p != '\0' && n < MAX_ARGS)
	{
		while (*p == ' ' || *p == '\t')
			p++;
		if (*p == '\0')
			break;

		if (*p == '"')
		{
			p++;
			argv[n++] = p;
			while (*p != '\0' && *p != '"')
				p++;
		}
		else
		{
			argv[n++] = p;
			while (*p != '\0' && *p != ' ' && *p != '\t')
				p++;
		}

		if (*p != '\0')
			*p++ = '\0';
	}
	argv[n] = NULL;

	for_main.argc = n;
	for_main.argv = argv;
	for_main.envp = NULL;

	return &for_main;
}
