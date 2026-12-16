/* Minimal ATmega328P register declarations used by the CrispLib probe. */
#ifndef ACK_AVR_PROBE_IO_H
#define ACK_AVR_PROBE_IO_H

#define _SFR8(address) (*(volatile unsigned char *)(address))
#define _SFR16(address) (*(volatile unsigned *)(address))
#define _BV(bit) (1U << (bit))
#define PINB _SFR8(0x23)
#define DDRB _SFR8(0x24)
#define PORTB _SFR8(0x25)
#define PINC _SFR8(0x26)
#define DDRC _SFR8(0x27)
#define PORTC _SFR8(0x28)
#define PIND _SFR8(0x29)
#define DDRD _SFR8(0x2a)
#define PORTD _SFR8(0x2b)
#define TIMSK1 _SFR8(0x6f)
#define TCCR1A _SFR8(0x80)
#define TCCR1B _SFR8(0x81)
#define TCNT1 _SFR16(0x84)
#define CS11 1
#define CS10 0

#endif
