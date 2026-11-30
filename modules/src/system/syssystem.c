#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <stdint.h>
#include "system.h"

static int execution_error(const char* program, int error)
{
	fprintf(stderr, "cannot execute %s: %s\n", program, strerror(error));
	errno = error;
	return 127 << 8;
}

#if defined(__EMSCRIPTEN__)
#include <emscripten.h>

/* The hosted compiler keeps the native driver's descriptor/argument logic.
 * A worker supplies a fresh Wasm instance for each requested child process;
 * it also forwards the descriptors redirected by the driver. */
EM_JS(int, wasm_run_stage, (const char* program, const char* const* argv), {
	if (typeof Module['ackRunStage'] !== 'function')
		return -1;
	var args = [];
	for (var p = argv; HEAPU32[p >> 2]; p += 4)
		args.push(UTF8ToString(HEAPU32[p >> 2]));
	return Module['ackRunStage'](UTF8ToString(program), args);
});

int sys_system(const char* prog, const char* const* arglist)
{
	int status = wasm_run_stage(prog, arglist);
	return status < 0 ? execution_error(prog, ENOSYS) : status;
}

#elif defined(_WIN32) || defined(WIN32)
#include <process.h>

/* The Windows CRT spawn functions concatenate argv strings before starting
 * the child. Quote for the child's CRT parser, not for cmd.exe: carets do not
 * protect whitespace from that parser. Runs of backslashes are doubled only
 * before a quote or the final delimiter. */
static char* quote_argument(const char* word)
{
	size_t length = strlen(word);
	size_t backslashes = 0;
	int quoted = length == 0 || strpbrk(word, " \t") != NULL;
	char* result;
	char* out;
	if (length > (SIZE_MAX - 3) / 2)
	{
		errno = E2BIG;
		return NULL;
	}
	result = malloc(2 * length + 3);
	if (!result)
	{
		errno = ENOMEM;
		return NULL;
	}
	out = result;
	if (quoted)
		*out++ = '"';
	for (;;)
	{
		char c = *word++;
		if (c == '\\')
		{
			backslashes++;
			continue;
		}
		if (c == '"' || (c == '\0' && quoted))
			for (size_t i = 0; i < backslashes; i++)
				*out++ = '\\';
		while (backslashes != 0)
		{
			*out++ = '\\';
			backslashes--;
		}
		if (c == '\0')
			break;
		if (c == '"')
			*out++ = '\\';
		*out++ = c;
	}
	if (quoted)
		*out++ = '"';
	*out = '\0';
	return result;
}

int sys_system(const char* prog, const char* const* arglist)
{
	size_t count = 0;
	char** quoted;
	char* executable = NULL;
	size_t length = strlen(prog);
	intptr_t status = -1;
	int saved_errno;
	unsigned int exit_code;
	if (length > SIZE_MAX - 5)
		return execution_error(prog, E2BIG);
	while (arglist[count])
	{
		if (count >= SIZE_MAX / sizeof(*quoted) - 1)
			return execution_error(prog, E2BIG);
		count++;
	}
	quoted = calloc(count + 1, sizeof(*quoted));
	if (!quoted)
	{
		errno = ENOMEM;
	}
	else
	{
		/* The old launcher explicitly selected .exe, rather than allowing
		 * the CRT's extension search to prefer a same-named .com file. */
		executable = malloc(length + 5);
		if (!executable)
		{
			errno = ENOMEM;
			goto done;
		}
		for (size_t i = 0; i <= length; i++)
			executable[i] = prog[i] == '/' ? '\\' : prog[i];
		if (!(length >= 4 && executable[length - 4] == '.' &&
			(executable[length - 3] == 'e' || executable[length - 3] == 'E') &&
			(executable[length - 2] == 'x' || executable[length - 2] == 'X') &&
			(executable[length - 1] == 'e' || executable[length - 1] == 'E')))
			strcpy(executable + length, ".exe");
		for (size_t i = 0; i < count; i++)
		{
			/* A valid executable path has no quotes and ends in .exe, so its
			 * quoting also obeys the CRT's special rules for argv[0]. */
			quoted[i] = quote_argument(i == 0 ? executable : arglist[i]);
			if (!quoted[i])
				goto done;
		}
		/* This avoids a second command-shell parse and preserves the CRT
		 * descriptors redirected by ack's driver. */
		status = _spawnvp(_P_WAIT, executable, (const char* const*)quoted);
	}

done:
	saved_errno = errno;
	free(executable);
	if (quoted)
	{
		for (size_t i = 0; i < count; i++)
			free(quoted[i]);
		free(quoted);
	}
	if (status == -1)
		return execution_error(prog, saved_errno);
	/* Both callers decode a POSIX-style wait status. Windows returns the
	 * child exit code directly; retain failure even when its low byte is 0. */
	exit_code = (unsigned int)status & 255;
	if (status != 0 && exit_code == 0)
		exit_code = 1;
	return exit_code << 8;
}

#else
/* Single quotes preserve one POSIX shell argument, including an empty one.
 * A literal quote is represented by closing the quoted segment, emitting an
 * escaped quote, and starting another quoted segment. */
static char* append_argument(char* out, const char* word)
{
	*out++ = '\'';
	for (; *word; word++)
	{
		if (*word == '\'')
		{
			memcpy(out, "'\\''", 4);
			out += 4;
		}
		else
			*out++ = *word;
	}
	*out++ = '\'';
	return out;
}

int sys_system(const char* prog, const char* const* arglist)
{
	size_t length = strlen(prog);
	size_t size;
	char* command;
	char* out;
	int status;
	int saved_errno;
	if (length > (SIZE_MAX - 3) / 4)
	{
		return execution_error(prog, E2BIG);
	}
	size = 4 * length + 3;
	for (const char* const* arg = arglist + 1; *arg; arg++)
	{
		length = strlen(*arg);
		if (size > SIZE_MAX - 3 || length > (SIZE_MAX - size - 3) / 4)
		{
			return execution_error(prog, E2BIG);
		}
		size += 4 * length + 3;
	}
	command = malloc(size);
	if (!command)
	{
		return execution_error(prog, ENOMEM);
	}
	out = append_argument(command, prog);
	for (const char* const* arg = arglist + 1; *arg; arg++)
	{
		*out++ = ' ';
		out = append_argument(out, *arg);
	}
	*out = '\0';
	status = system(command);
	saved_errno = errno;
	free(command);
	if (status == -1)
		return execution_error(prog, saved_errno);
	errno = saved_errno;
	return status;
}
#endif
