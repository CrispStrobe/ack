#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sim_avr.h"
#include "sim_hex.h"
#include "sim_irq.h"
#include "avr_uart.h"

#define AVR_FLASH_BYTES 0x8000
#define UART_CAPTURE 256
#define RUN_BUDGET 3000000
/* Two 8N1 frames cover the UART shift register and UDR0. */
#define UART_SETTLE_CYCLES (2 * 10 * 16 * (103 + 1))

struct uart_capture {
    char bytes[UART_CAPTURE];
    size_t len;
    int overflow;
};

static void uart_output_hook(struct avr_irq_t *irq, uint32_t value, void *param)
{
    struct uart_capture *capture = param;

    (void)irq;
    if (capture->len < sizeof(capture->bytes))
        capture->bytes[capture->len++] = (char)(value & 0xff);
    else
        capture->overflow = 1;
}

static void print_escaped(FILE *stream, const char *text, size_t len)
{
    for (size_t i = 0; i < len; i++) {
        unsigned char c = (unsigned char)text[i];
        if (c == '\n')
            fputs("\\n", stream);
        else if (c == '\r')
            fputs("\\r", stream);
        else if (c >= 32 && c < 127)
            fputc(c, stream);
        else
            fprintf(stream, "\\x%02x", c);
    }
}

/* Replay the exact driver Intel HEX in simavr.  The completion check
 * requires the intended boot terminal PC, reads main's r24:r25 return word,
 * and waits for the UART output event to deliver the final byte within the
 * emulator budget. */
int main(int argc, char **argv)
{
    if (argc != 5) {
        fprintf(stderr,
                "usage: %s <probe.hex> <terminal-byte-addr> <expected-uart-line> <expected-exit>\n",
                argv[0]);
        return 2;
    }
    uint32_t terminal = (uint32_t)strtoul(argv[2], NULL, 0);
    const char *expected_line = argv[3];
    unsigned expected_exit = (unsigned)strtoul(argv[4], NULL, 0);
    char expected[UART_CAPTURE];
    int expected_len = snprintf(expected, sizeof(expected), "%s%s", expected_line,
                                *expected_line ? "\n" : "");
    if (expected_len < 0 || (size_t)expected_len >= sizeof(expected)) {
        fprintf(stderr, "fixture: expected UART line too long\n");
        return 2;
    }

    uint32_t size = 0, start = 0;
    uint8_t *bytes = read_ihex_file(argv[1], &size, &start);
    if (bytes == NULL || start != 0 || size == 0 || size > AVR_FLASH_BYTES) {
        fprintf(stderr, "fixture: cannot load Intel HEX within the 32 KiB ATmega328P flash\n");
        free(bytes);
        return 2;
    }

    if ((terminal & 1) || terminal >= size || size - terminal < 2 ||
        bytes[terminal] != 0xff || bytes[terminal + 1] != 0xcf) {
        fprintf(stderr, "fixture: invalid terminal self-jump\n");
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
    memset(avr->data + 0x0100, 0xa5, avr->ramend + 1 - 0x0100);

    uint32_t flags = 0;
    avr_ioctl(avr, AVR_IOCTL_UART_GET_FLAGS('0'), &flags);
    flags &= ~AVR_UART_FLAG_STDIO;
    avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &flags);
    avr_irq_t *uart_out = avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT);
    if (uart_out == NULL) {
        fprintf(stderr, "fixture: no USART0 output IRQ\n");
        avr_terminate(avr);
        free(bytes);
        return 2;
    }
    struct uart_capture capture = {0};
    avr_irq_register_notify(uart_out, uart_output_hook, &capture);
    avr_loadcode(avr, bytes, size, start);
    free(bytes);

    int reached = 0;
    int settled = 0;
    unsigned exit_code = 0;
    unsigned long long terminal_cycle = 0;
    for (unsigned i = 0; i < RUN_BUDGET; ++i) {
        uint32_t pc = avr->pc;
        int state = avr_run(avr);
        if (state == cpu_Done || state == cpu_Crashed)
            break;
        if (!reached && pc == terminal && avr->pc == terminal) {
            reached = 1;
            exit_code = avr->data[24] | (avr->data[25] << 8);
            terminal_cycle = avr->cycle;
        }
        if (reached && avr->cycle - terminal_cycle >= UART_SETTLE_CYCLES) {
            settled = 1;
            break;
        }
    }

    int output_ok = !capture.overflow && capture.len == (size_t)expected_len &&
                    memcmp(capture.bytes, expected, (size_t)expected_len) == 0;
    int passed = settled && exit_code == expected_exit && output_ok;
    if (!passed) {
        fprintf(stderr,
                "fixture failed: reached_terminal=%d exit=%u uart=\"", reached, exit_code);
        print_escaped(stderr, capture.bytes, capture.len);
        fprintf(stderr, "\" expected uart=\"");
        print_escaped(stderr, expected, (size_t)expected_len);
        fprintf(stderr, "\" expected exit=%u\n", expected_exit);
    } else {
        printf("cycles=%llu exit=%u uart=\"", terminal_cycle, exit_code);
        print_escaped(stdout, capture.bytes, capture.len);
        printf("\" bytes=%zu\n", capture.len);
    }
    avr_terminate(avr);
    return passed ? 0 : 1;
}
