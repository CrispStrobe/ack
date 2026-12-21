#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "sim_avr.h"
#include "sim_hex.h"

/* Optional simavr replay for the experimental ATmega328P driver Intel HEX.
 * It loads the exact HEX bytes at address 0, runs the 16 MHz ATmega328P model
 * and accepts the boot self-jump only with the expected SRAM exit word. */
int main(int argc, char **argv)
{
    if (argc != 3) {
        fprintf(stderr, "usage: %s <probe.hex> <expected-exit>\n", argv[0]);
        return 2;
    }
    uint32_t size = 0, start = 0;
    uint8_t *bytes = read_ihex_file(argv[1], &size, &start);
    if (bytes == NULL || start != 0) {
        fprintf(stderr, "fixture: cannot read Intel HEX\n");
        free(bytes);
        return 2;
    }

    avr_t *avr = avr_make_mcu_by_name("atmega328p");
    if (avr == NULL || avr_init(avr) != 0) {
        fprintf(stderr, "fixture: cannot create atmega328p\n");
        free(bytes);
        return 2;
    }
    avr->frequency = 16000000;
    avr_loadcode(avr, bytes, size, start);
    free(bytes);

    int passed = 0;
    for (unsigned i = 0; i < 200000; ++i) {
        uint32_t pc = avr->pc;
        int state = avr_run(avr);
        if (state == cpu_Done || state == cpu_Crashed)
            break;
        if (pc < avr->flashend && avr->pc == pc &&
                avr->flash[pc] == 0xff && avr->flash[pc + 1] == 0xcf) {
            unsigned result = avr->data[0x100] | (avr->data[0x101] << 8);
            printf("cycles=%llu exit=%u\n", (unsigned long long)avr->cycle, result);
            passed = result == (unsigned)strtoul(argv[2], NULL, 0);
            break;
        }
    }

    if (!passed)
        fprintf(stderr, "fixture did not reach its exit loop with exit %s\n", argv[2]);
    avr_terminate(avr);
    return passed ? 0 : 1;
}
