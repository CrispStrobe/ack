#include "host.h"

int main(int argc, char* argv[])
{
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
