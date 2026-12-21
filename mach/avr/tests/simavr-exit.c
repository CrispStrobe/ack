#include <stdint.h>
#include <stdio.h>
#include "sim_avr.h"
#include "sim_elf.h"

/* Cross-check the ATmega328P ELF made with stub.s. */
int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: %s <fixture.elf>\n", argv[0]);
        return 2;
    }
    elf_firmware_t firmware = {0};
    if (elf_read_firmware(argv[1], &firmware) != 0)
        return 2;

    avr_t *avr = avr_make_mcu_by_name("atmega328p");
    if (avr == NULL || avr_init(avr) != 0)
        return 2;
    avr->frequency = 16000000;
    avr_load_firmware(avr, &firmware);

    int passed = 0;
    for (unsigned i = 0; i < 100000; ++i) {
        uint32_t pc = avr->pc;
        int state = avr_run(avr);
        if (state == cpu_Done || state == cpu_Crashed)
            break;
        if (pc < avr->flashend && avr->pc == pc &&
                avr->flash[pc] == 0xff && avr->flash[pc + 1] == 0xcf) {
            unsigned result = avr->data[0x100] | (avr->data[0x101] << 8);
            printf("cycles=%llu exit=%u\n", (unsigned long long)avr->cycle, result);
            passed = result == 42;
            break;
        }
    }

    if (!passed)
        fprintf(stderr, "fixture did not reach its exit loop with result 42\n");
    avr_terminate(avr);
    return passed ? 0 : 1;
}
