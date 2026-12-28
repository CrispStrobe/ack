#include "host.h"

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <stdio.h>
#include <stdlib.h>

static int binary_stream(FILE* stream)
{
	int fd = _fileno(stream);
	return fd < 0 || _setmode(fd, _O_BINARY) != -1;
}
#endif

int main(int argc, char* argv[])
{
#ifdef _WIN32
	/* EM console and file operations carry bytes, including CR and Ctrl-Z. */
	if (_set_fmode(_O_BINARY) != 0 || !binary_stream(stdin)
	    || !binary_stream(stdout) || !binary_stream(stderr))
	{
		fputs("em_int: cannot configure binary I/O\n", stderr);
		return EXIT_FAILURE;
	}
#endif
	return em_int_main(argc, argv);
}

#if defined(__EMSCRIPTEN__) && defined(ACK_CIRCUIT_HOST)
#include <emscripten.h>
#include <stdio.h>

/* ccall's asynchronous mode preserves the host interpreter across Circuit
 * replies. The browser worker supplies only a fixed image and a budget. */
EMSCRIPTEN_KEEPALIVE
int em_circuit_run(int instruction_limit)
{
	char budget[32];
	char *argv[] = { "em_int", budget, "program.out", NULL };

	if (instruction_limit < 1)
		return 2;
	snprintf(budget, sizeof budget, "-n%d", instruction_limit);
	return em_int_main(3, argv);
}
#endif
