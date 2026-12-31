/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include "out.h"
#include "const.h"
#include "debug.h"
#include "defs.h"
#include "orig.h"
#include "sym.h"
#include "relocate.h"

extern int flagword;

#define UBYTE(x) ((x)&BYTEMASK)

static uint16_t read2(char* addr, int type)
{
	if (type & RELBR)
		return (UBYTE(addr[0]) << WIDTH) + UBYTE(addr[1]);
	else
		return (UBYTE(addr[1]) << WIDTH) + UBYTE(addr[0]);
}

/* RELWR orders 16-bit words, just as in RELO4; RELBR orders bytes within each word. */
static unsigned word_shift(unsigned word, uint16_t type)
{
	return 16 * ((type & RELWR) ? 3 - word : word);
}

static uint64_t read8(char* addr, uint16_t type)
{
	uint64_t value = 0;
	for (unsigned i = 0; i < 4; i++)
		value |= (uint64_t)read2(addr + 2 * i, type) << word_shift(i, type);
	return value;
}

static void write8(char* addr, uint16_t type, uint64_t value)
{
	unsigned char* bytes = (unsigned char*)addr;
	for (unsigned i = 0; i < 4; i++)
	{
		uint16_t word = value >> word_shift(i, type);
		unsigned high = (type & RELBR) ? 0 : 1;
		bytes[2 * i + high] = word >> 8;
		bytes[2 * i + 1 - high] = word;
	}
}

static uint32_t read4(char* addr, int type)
{
	unsigned short word0, word1;

	if (type & RELBR)
	{
		word0 = (UBYTE(addr[0]) << WIDTH) + UBYTE(addr[1]);
		word1 = (UBYTE(addr[2]) << WIDTH) + UBYTE(addr[3]);
	}
	else
	{
		word0 = (UBYTE(addr[1]) << WIDTH) + UBYTE(addr[0]);
		word1 = (UBYTE(addr[3]) << WIDTH) + UBYTE(addr[2]);
	}
	if (type & RELWR)
		return ((uint32_t)word0 << (2 * WIDTH)) + word1;
	else
		return ((uint32_t)word1 << (2 * WIDTH)) + word0;
}

/* Extend a field narrower than 32 bits without shifting into a signed
 * sign bit or relying on an arithmetic right shift. */
static int32_t signed_field(uint32_t value, unsigned bits)
{
	uint32_t sign = UINT32_C(1) << (bits - 1);
	return (int32_t)(value & (sign - 1)) - (int32_t)(value & sign);
}

/* VideoCore 4 fixups are complex as we need to patch the instruction in
 * one of several different ways (depending on what the instruction is).
 */

static uint32_t get_vc4_valu(char* addr)
{
	uint16_t opcode = read2(addr, 0);

	if ((opcode & 0xff00) == 0xe700)
	{
		/* ld<w> rd, $+o:  [1110 0111 ww 0 d:5] [11111 o:27]
		 * st<w> rd, $+o:  [1110 0111 ww 1 d:5] [11111 o:27]
		 */

		return (uint32_t)signed_field(read4(addr + 2, 0), 27);
	}

	if ((opcode & 0xf080) == 0x9000)
	{
		/* b<cc> $+o*2:  [1001 cccc 0ooo oooo] [oooo oooo oooo oooo]
		 * Yes, big-endian (the first 16 bits is the MSB).
		 */

		return (uint32_t)(signed_field(read4(addr, RELWR), 23) * 2);
	}

	if ((opcode & 0xf080) == 0x9080)
	{
		/* bl $+o*2:  [1001 oooo 1ooo oooo] [oooo oooo oooo oooo]
		 * Yes, big-endian (the first 16 bits is the MSB).
		 * (Note that o is split.)
		 */

		uint32_t value = read4(addr, RELWR);
		uint32_t lov = value & 0x007fffff;
		uint32_t hiv = value & 0x0f000000;
		return (uint32_t)(signed_field(lov | (hiv >> 1), 27) * 2);
	}

	if ((opcode & 0xffe0) == 0xe500)
	{
		/* lea: [1110 0101 000 d:5] [o:32] */

		return read4(addr + 2, 0);
	}

	fatal("unrecognised VC4 instruction 0x%04x", (unsigned int)opcode);
}

static bool is_powerpc_memory_op(uint32_t opcode)
{
	/* Tests for any PowerPC memory indirection instruction (or
	 * addi) where the payload is a *signed* 16-bit value. */
	switch ((opcode & 0xfc000000) >> 26)
	{
		case 14: /* addi */
		case 34: /* lbz */
		case 48: /* lfs */
		case 50: /* lfd */
		case 42: /* lha */
		case 40: /* lhz */
		case 32: /* lwz */
		case 38: /* stb */
		case 52: /* stfs */
		case 54: /* stfd */
		case 44: /* sth */
		case 36: /* stw */
			return true;
	}

	return false;
}

/* PowerPC fixups are complex as we need to patch up to the next two
 * instructions in one of several different ways, depending on what the
 * instructions area.
 */

static uint32_t get_powerpc_valu(char* addr, uint16_t type)
{
	uint32_t opcode1 = read4(addr + 0, type);
	uint32_t opcode2;

	if ((opcode1 & 0xfc000000) == 0x48000000)
	{
		/* branch instruction */
		return opcode1 & 0x03fffffd;
	}

	opcode2 = read4(addr + 4, type);
	if (((opcode1 & 0xfc1f0000) == 0x3c000000) && ((opcode2 & 0xfc000000) == 0x60000000))
	{
		/* addis / ori instruction pair */
		return ((opcode1 & 0xffff) << 16) | (opcode2 & 0xffff);
	}
	else if (((opcode1 & 0xfc1f0000) == 0x3c000000) && is_powerpc_memory_op(opcode2))
	{
		/* addis / memoryop instruction pair */
		uint16_t hi = opcode1 & 0xffff;
		uint16_t lo = opcode2 & 0xffff;

		/* Undo the sign adjustment (see mach/powerpc/as/mach5.c). */

		if (lo > 0x7fff)
			hi--;

		return ((uint32_t)hi << 16) | lo;
	}

	fatal(
	    "Don't know how to read from PowerPC fixup on instructions 0x%08lx+0x%08lx",
	    (unsigned long)opcode1, (unsigned long)opcode2);
}

/* RELOPPC_LIS stores a signed 26-bit offset in the low bits. */
static uint32_t get_lis_valu(char* addr, uint16_t type)
{
	uint32_t valu = read4(addr, type) & 0x03ffffff;
	if (valu & 0x02000000)
		valu |= 0xfc000000; /* sign extension */
	return valu;
}

/* AVR (mach/avr/as).  Two families of fixups:
 *
 *  - the branch fields hold a signed *word* offset, while every other AVR
 *    fixup and the whole linker work in byte addresses, so the getters here
 *    double the stored offset (and the putters halve it);
 *  - the lo8/hi8 family stores the *encoded* byte (the low byte, the high
 *    byte, or one of those of a code *word* address, which the assembler
 *    already divided by two), so the getter has to put it back on the same
 *    scale as a byte address before the symbol's value is added and the
 *    putter extracts the byte again.  That keeps the arithmetic exact as
 *    long as the section base of the code shares its alignment, which the
 *    ATmega328P platform guarantees (code at 0).
 */
static uint32_t get_avr13_valu(char* addr)
{
	return (uint32_t)(signed_field(read2(addr, 0), 12) * 2);
}

static uint32_t get_avr7_valu(char* addr)
{
	return (uint32_t)(signed_field(read2(addr, 0) >> 3, 7) * 2);
}

/* The 22-bit word address of jmp/call in the second halfword. */
static uint32_t get_avr_call_valu(char* addr)
{
	uint16_t hi = read2(addr, 0);
	uint16_t lo = read2(addr + 2, 0);
	uint32_t k = ((uint32_t)(hi >> 8) & 1) << 21
		| ((uint32_t)(hi >> 4) & 0xf) << 17
		| ((uint32_t)hi & 1) << 16 | lo;

	return k << 1;
}

/* The 8 bits of an LDI immediate, split over two nibbles. */
static uint32_t get_avr_ldi8(char* addr)
{
	return (UBYTE(addr[0]) & 0x0f) | ((uint32_t)(UBYTE(addr[1]) & 0x0f) << 4);
}

static uint32_t get_avr_hi8_valu(char* addr)
{
	return get_avr_ldi8(addr) << 8;
}

static uint32_t get_avr_lo8pm_valu(char* addr)
{
	return get_avr_ldi8(addr) << 1;
}

static uint32_t get_avr_hi8pm_valu(char* addr)
{
	return get_avr_ldi8(addr) << 9;
}

static uint32_t get_avr8hi_valu(char* addr)
{
	return (uint32_t)UBYTE(addr[0]) << 8;
}

static uint32_t get_avrpm_valu(char* addr)
{
	return (uint32_t)read2(addr, 0) << 1;
}

/* RELOTHUMBBL stores a signed 24-bit offset split over the two halfwords of
 * a Thumb-2 BL instruction: S and imm10 in the first halfword, J1, J2 and
 * imm11 in the second (see mach/thumb/as/mach5.c). */
static uint32_t get_thumbbl_valu(char* addr)
{
	uint16_t hw1 = read2(addr, 0);
	uint16_t hw2 = read2(addr + 2, 0);
	uint32_t s = (hw1 >> 10) & 1;
	uint32_t j1 = (hw2 >> 13) & 1;
	uint32_t j2 = (hw2 >> 11) & 1;
	uint32_t i1 = !(j1 ^ s);
	uint32_t i2 = !(j2 ^ s);
	uint32_t value = (s << 24) | (i1 << 23) | (i2 << 22)
		| ((hw1 & 0x3ff) << 12) | ((hw2 & 0x7ff) << 1);

	/* sign extend from bit 24 */
	return (uint32_t)signed_field(value, 25);
}

/* RELOARM is used for ARM mode B and BL instructions only: the low 24 bits
 * hold the word displacement, the top eight bits are the condition and the
 * instruction bits and are kept. */
static uint32_t get_arm_valu(char* addr)
{
	uint32_t value = read4(addr, 0) & 0x00ffffff;

	if (value & 0x00800000)
		value |= 0xff000000; /* sign extension */
	return value << 2;
}

/* RELOMIPS is used for j and b instructions only. */
static uint32_t get_mips_valu(char* addr)
{
	uint32_t value = read4(addr, 0);
	switch (value >> 26)
	{
		case 2: /* j */
		case 3: /* jal */
		case 29: /* jalx */
			/* Unsigned 26-bit payload. */
			value = value & ((1 << 26) - 1);
			break;

		default: /* assume everything else is a b, there are lots */
			/* Signed 16-bit payload. */
			value &= 0xffff;
			if (value & 0x8000)
				value |= 0xffff0000;
			break;
	}

	/* The value has two implicit zero bits on the bottom. */
	value <<= 2;
	return value;
}

/*
 * The bits in type indicate how many bytes the value occupies and what
 * significance should be attributed to each byte.
 */
static uint32_t getvalu(char* addr, uint16_t type)
{
	switch (type & RELSZ)
	{
		case RELO1:
			return UBYTE(addr[0]);
		case RELO1HI:
			/* The byte holds bits 15..8 of the addend. */
			return UBYTE(addr[0]) << 8;
		case RELO1HC:
			/* The byte is a 0..255 addend; the carry into the high
			 * byte must happen after the symbol value is added. */
			return UBYTE(addr[0]);
		case RELO2:
		case RELO2HI:
		case RELO2HISAD:
			return read2(addr, type);
		case RELO4:
			return read4(addr, type);
		case RELOPPC:
			return get_powerpc_valu(addr, type);
		case RELOPPC_LIS:
			return get_lis_valu(addr, type);
		case RELOVC4:
			return get_vc4_valu(addr);
		case RELOMIPS:
			return get_mips_valu(addr);
		case RELOTHUMBBL:
			return get_thumbbl_valu(addr);
		case RELOARM:
			return get_arm_valu(addr);
		case RELO8051A: /* the low 11 bits; relocate() adds the page */
			return ((UBYTE(addr[0]) >> 5) & 7) << 8 | UBYTE(addr[1]);
		case RELOAVR13:
			return get_avr13_valu(addr);
		case RELOAVR7:
			return get_avr7_valu(addr);
		case RELOAVRCALL:
			return get_avr_call_valu(addr);
		case RELOAVRLO8:
			return get_avr_ldi8(addr);
		case RELOAVRHI8:
			return get_avr_hi8_valu(addr);
		case RELOAVRLO8PM:
			return get_avr_lo8pm_valu(addr);
		case RELOAVRHI8PM:
			return get_avr_hi8pm_valu(addr);
		case RELOAVR8HI:
			return get_avr8hi_valu(addr);
		case RELOAVRPM:
			return get_avrpm_valu(addr);
		default:
			fatal("can't read relocation type %x", type & RELSZ);
	}
	UNREACHABLE_CODE;
}

static void write2(uint16_t valu, char* addr, int type)
{
	if (type & RELBR)
	{
		addr[0] = valu >> WIDTH;
		addr[1] = valu;
	}
	else
	{
		addr[0] = valu;
		addr[1] = valu >> WIDTH;
	}
}

static void write4(uint32_t valu, char* addr, int type)
{
	unsigned short word0, word1;

	if (type & RELWR)
	{
		word0 = valu >> (2 * WIDTH);
		word1 = valu;
	}
	else
	{
		word0 = valu;
		word1 = valu >> (2 * WIDTH);
	}
	if (type & RELBR)
	{
		addr[0] = word0 >> WIDTH;
		addr[1] = word0;
		addr[2] = word1 >> WIDTH;
		addr[3] = word1;
	}
	else
	{
		addr[0] = word0;
		addr[1] = word0 >> WIDTH;
		addr[2] = word1;
		addr[3] = word1 >> WIDTH;
	}
}

/* VideoCore 4 fixups are complex as we need to patch the instruction in
 * one of several different ways (depending on what the instruction is).
 */

static void put_vc4_valu(char* addr, uint32_t value)
{
	uint16_t opcode = read2(addr, 0);

	if ((opcode & 0xff00) == 0xe700)
	{
		/* ld<w> rd, o, (pc):  [1110 0111 ww 0 d:5] [11111 o:27]
		 * st<w> rd, o, (pc):  [1110 0111 ww 1 d:5] [11111 o:27]
		 */

		uint32_t v = read4(addr + 2, 0);
		v &= 0xf8000000;
		v |= value & 0x07ffffff;
		write4(v, addr + 2, 0);
	}
	else if ((opcode & 0xf080) == 0x9000)
	{
		/* b<cc> dest:  [1001 cccc 0ooo oooo] [oooo oooo oooo oooo]
		 * Yes, big-endian (the first 16 bits is the MSB).
		 */

		uint32_t v = read4(addr, RELWR);
		v &= 0xff800000;
		v |= (value / 2) & 0x007fffff;
		write4(v, addr, RELWR);
	}
	else if ((opcode & 0xf080) == 0x9080)
	{
		/* bl dest:  [1001 oooo 1ooo oooo] [oooo oooo oooo oooo]
		 * Yes, big-endian (the first 16 bits is the MSB).
		 * (Note that o is split.)
		 */

		uint32_t v = read4(addr, RELWR);
		uint32_t lovalue = (value / 2) & 0x007fffff;
		uint32_t hivalue = (value / 2) & 0x07800000;
		v &= 0xf0800000;
		v |= lovalue | (hivalue << 1);
		write4(v, addr, RELWR);
	}
	else if ((opcode & 0xffe0) == 0xe500)
	{
		/* lea: [1110 0101 000 d:5] [o:32] */

		write4(value, addr + 2, 0);
	}
	else
		fatal("unrecognised VC4 instruction 0x%04x", (unsigned int)opcode);
}

/* PowerPC fixups are complex as we need to patch up to the next two
 * instructions in one of several different ways, depending on what the
 * instructions area.
 */

static void put_powerpc_valu(char* addr, uint32_t value, uint16_t type)
{
	uint32_t opcode1 = read4(addr + 0, type);
	uint32_t opcode2;

	if ((opcode1 & 0xfc000000) == 0x48000000)
	{
		/* branch instruction */
		uint32_t i = opcode1 & ~0x03fffffd;
		i |= value & 0x03fffffd;
		write4(i, addr, type);
		return;
	}

	opcode2 = read4(addr + 4, type);
	if (((opcode1 & 0xfc1f0000) == 0x3c000000) && ((opcode2 & 0xfc000000) == 0x60000000))
	{
		/* addis / ori instruction pair */
		uint16_t hi = value >> 16;
		uint16_t lo = value & 0xffff;

		write4((opcode1 & 0xffff0000) | hi, addr + 0, type);
		write4((opcode2 & 0xffff0000) | lo, addr + 4, type);
	}
	else if (((opcode1 & 0xfc1f0000) == 0x3c000000) && is_powerpc_memory_op(opcode2))
	{
		/* addis / memoryop instruction pair */
		uint16_t hi = value >> 16;
		uint16_t lo = value & 0xffff;

		/* Apply the sign adjustment (see mach/powerpc/as/mach5.c). */

		if (lo > 0x7fff)
			hi++;

		write4((opcode1 & 0xffff0000) | hi, addr + 0, type);
		write4((opcode2 & 0xffff0000) | lo, addr + 4, type);
	}

	else
		fatal(
		    "Don't know how to write a PowerPC fixup to instructions 0x%08lx+0x%08lx",
		    (unsigned long)opcode1, (unsigned long)opcode2);
}

/* Writes a PowerPC lis instruction. */
static void put_lis_valu(char* addr, uint32_t value, uint16_t type)
{
	uint32_t opcode, reg;
	uint16_t hi, lo;
	bool ha16;

	/* ha16 flag in high bit, in next 5 bits */
	opcode = read4(addr, type);
	ha16 = opcode >> 31;
	reg = (opcode >> 26) & 0x1f;

	/*
	 * Apply the sign adjustment if the ha16 flag is set and the
	 * low half is a negative signed 16-bit integer.
	 */
	hi = value >> 16;
	lo = value & 0xffff;
	if (ha16 && lo > 0x7fff)
		hi++;

	/* Assemble lis reg, hi == addis reg, r0, hi. */
	opcode = (15 << 26) | (reg << 21) | (0 << 16) | hi;
	write4(opcode, addr, type);
}

/* RELOTHUMBBL is the split 24-bit offset of a Thumb BL. */
static void put_thumbbl_valu(char* addr, uint32_t value)
{
	uint32_t s = (value >> 24) & 1;
	uint32_t i1 = (value >> 23) & 1;
	uint32_t i2 = (value >> 22) & 1;
	uint32_t j1 = !(i1 ^ s);
	uint32_t j2 = !(i2 ^ s);

	write2(0xf000 | (s << 10) | ((value >> 12) & 0x3ff), addr, 0);
	write2(0xd000 | (j1 << 13) | (j2 << 11) | ((value >> 1) & 0x7ff), addr + 2, 0);
}

/* RELOARM: insert the word displacement into bits 23..0 of the branch. */
static void put_arm_valu(char* addr, uint32_t value)
{
	uint32_t opcode = read4(addr, 0);

	if (value & 3)
		fatal("invalid ARM branch relocation value 0x%lx",
		    (unsigned long) value);

	value = (value >> 2) & 0x00ffffff;
	write4((opcode & 0xff000000) | value, addr, 0);
}

/* RELOMIPS is used for j and b instructions only. */
static void put_mips_valu(char* addr, uint32_t value)
{
	uint32_t opcode = read4(addr, 0);

	/* The two bottom zero bits are implicit. */
	if (value & 3)
		fatal("invalid MIPS relocation value 0x%lx", (unsigned long)value);
	value >>= 2;

	switch (opcode >> 26)
	{
		case 2: /* j */
		case 3: /* jal */
		case 29: /* jalx */
			/* Unsigned 26-bit payload. */
			value = value & ((1 << 26) - 1);
			opcode = opcode & ~((1 << 26) - 1);
			break;

		default: /* assume everything else is a b, there are lots */
			/* Signed 16-bit payload. */
			value = value & ((1 << 16) - 1);
			opcode = opcode & ~((1 << 16) - 1);
			break;
	}

	write4(opcode | value, addr, 0);
}

/* AVR (see the getters above): put the byte address back on the scale the
 * field uses before extracting the offset or the byte. */
static void put_avr_ldi8(char* addr, uint32_t value)
{
	addr[0] = (addr[0] & 0xf0) | (value & 0xf);
	addr[1] = (addr[1] & 0xf0) | ((value >> 4) & 0xf);
}

static void put_avr13_valu(char* addr, uint32_t value)
{
	write2((read2(addr, 0) & 0xf000) | ((value >> 1) & 0x0fff), addr, 0);
}

static void put_avr7_valu(char* addr, uint32_t value)
{
	write2((read2(addr, 0) & 0xfc07) | (((value >> 1) & 0x7f) << 3), addr, 0);
}

static void put_avr_call_valu(char* addr, uint32_t value)
{
	uint32_t k = value >> 1;
	uint16_t hi = read2(addr, 0) & 0xfe0e;	/* keep the opcode bits */

	hi |= ((k >> 17) & 0xf) << 4;
	hi |= ((k >> 21) & 1) << 8;
	hi |= (k >> 16) & 1;
	write2(hi, addr, 0);
	write2((uint16_t)(k & 0xffff), addr + 2, 0);
}

/*
 * The bits in type indicate how many bytes the value occupies and what
 * significance should be attributed to each byte.
 * We do not check for overflow.
 */
static void putvalu(uint32_t valu, char* addr, uint16_t type)
{

	switch (type & RELSZ)
	{
		case RELO1:
			addr[0] = valu;
			break;
		case RELO1HI:
			addr[0] = valu >> 8;
			break;
		case RELO1HC:
			addr[0] = valu >> 8;
			break;
		case RELO2:
			write2(valu, addr, type);
			break;
		case RELO2HI:
			write2(valu >> 16, addr, type);
			break;
		case RELO2HISAD:
			write2((valu >> 16) + !!(valu & 0x8000), addr, type);
			break;
		case RELO4:
			write4(valu, addr, type);
			break;
		case RELOPPC:
			put_powerpc_valu(addr, valu, type);
			break;
		case RELOPPC_LIS:
			put_lis_valu(addr, valu, type);
			break;
		case RELOVC4:
			put_vc4_valu(addr, valu);
			break;
		case RELOMIPS:
			put_mips_valu(addr, valu);
			break;
		case RELOTHUMBBL:
			put_thumbbl_valu(addr, valu);
			break;
		case RELOARM:
			put_arm_valu(addr, valu);
			break;
		case RELO8051A:
			addr[0] = (addr[0] & 0x1f) | (((valu >> 8) & 7) << 5);
			addr[1] = valu;
			break;
		case RELOAVR13:
			put_avr13_valu(addr, valu);
			break;
		case RELOAVR7:
			put_avr7_valu(addr, valu);
			break;
		case RELOAVRCALL:
			put_avr_call_valu(addr, valu);
			break;
		case RELOAVRLO8:
			put_avr_ldi8(addr, valu);
			break;
		case RELOAVRHI8:
			put_avr_ldi8(addr, valu >> 8);
			break;
		case RELOAVRLO8PM:
			put_avr_ldi8(addr, valu >> 1);
			break;
		case RELOAVRHI8PM:
			put_avr_ldi8(addr, valu >> 9);
			break;
		case RELOAVR8HI:
			addr[0] = (valu >> 8) & 0xff;
			break;
		case RELOAVRPM:
			write2(valu >> 1, addr, 0);
			break;
		default:
			fatal("can't write relocation type %x", type & RELSZ);
	}
}

extern struct outsect outsect[];
extern struct orig relorig[];

/*
 * RELO1HI stores only the high half of the addend in the byte, so the
 * target section has to start on a 256-byte boundary and so does this
 * module's part of it; otherwise the carry out of the low half would be
 * lost and the link would silently be wrong.
 */
static void check_high_byte_section(struct outrelo* relo, int sectindex)
{
	if ((relo->or_type & RELSZ) != RELO1HI || (flagword & RFLAG))
		return;
	if (((relorig[sectindex].org_size | outsect[sectindex].os_base) & 0xff) != 0)
		fatal("high-byte relocation into section %d: module offset 0x%lx and "
		      "base 0x%lx must both be 256-byte aligned",
		    sectindex, (unsigned long)relorig[sectindex].org_size,
		    (unsigned long)outsect[sectindex].os_base);
}

static bool signed_branch(uint16_t type)
{
	unsigned kind = type & RELSZ;
	return kind == RELOAVR13 || kind == RELOAVR7 || kind == RELOARM || kind == RELOTHUMBBL;
}

/*
 * There are two cases: `local' is an undefined external or common name,
 * or `local' is a section name.
 * First case: if the name has been defined in another module,
 * its value is known and can be added. Or_nami will be the
 * index of the name of the section in which this name was
 * defined. Otherwise we must change or_nami to the index of
 * this name in the name table of the output file and leave
 * its value unchanged.
 * Second case: we must update the value by the change
 * in position of the section of local.
 */
static unsigned relocation_delta(
    struct outrelo* relo, struct outname* names, uint64_t* delta)
{
	struct outname* local = &names[relo->or_nami];
	unsigned short index = NLocals;
	uint64_t valu = 0;

	if ((local->on_type & S_SCT))
	{
		int sectindex = (local->on_type & S_TYP) - S_MIN;

		if (sectindex < 0 || sectindex >= MAXSECT)
			fatal("invalid section symbol in relocation");
		check_high_byte_section(relo, sectindex);
		valu += relorig[sectindex].org_size;
		valu += outsect[sectindex].os_base;
		index += NGlobals + sectindex;
	}
	else
	{
		struct outname* name;
		extern struct outhead outhead;
		int local_typ = local->on_type & S_TYP;

		if (!(local->on_type & S_EXT) && local_typ != S_UND
		    && local_typ != S_ABS && !(local->on_type & S_COM))
		{
			int sectindex = local_typ - S_MIN;

			if (sectindex < 0 || sectindex >= MAXSECT)
				fatal("invalid local symbol section in relocation");
			check_high_byte_section(relo, sectindex);
			valu += local->on_valu;
			valu += relorig[sectindex].org_size;
			valu += outsect[sectindex].os_base;
			index += NGlobals + sectindex;
			*delta = valu;
			return index;
		}

		if (wide_objects && !(local->on_type & S_EXT))
			fatal("unsupported wide relocation symbol");
		if (local->on_mptr == NULL)
			fatal("missing relocation symbol name");
		name = searchname(local->on_mptr, hash(local->on_mptr));
		if (name == (struct outname*)0)
			fatal("name %s not found in pass 2", local->on_mptr);
		/* With -r keep the symbol even when it is already defined.
		 * Its address may be much larger than the signed branch field.
		 * The final link can then resolve it at the actual section base. */
		if (ISCOMMON(name) || ISUNDEFINED(name)
		    || ((flagword & RFLAG) && signed_branch(relo->or_type)))
		{
			index += indexof(name);
		}
		else
		{
			valu += name->on_valu;
			if ((name->on_type & S_TYP) == S_ABS)
			{
				index += NGlobals + outhead.oh_nsect;
			}
			else
			{
				index += NGlobals + (name->on_type & S_TYP) - S_MIN;
			}
		}
	}
	*delta = valu;
	return index;
}

/*
 * This routine relocates a value in a section pointed to by `emit', of
 * which the header is pointed to by `head'. Relocation is relative to the
 * names in `names'; `relo' tells how to relocate.
 */
void relocate(
    struct outhead* head, char* emit, struct outname names[], struct outrelo* relo, long off)
{
	/* Add a 32-bit slot and its relocation before truncating the result.
	 * A signed long cannot hold that sum on LLP64 or wasm32. */
	int64_t valu;
	int sectindex = (int)relo->or_sect - S_MIN;
	extern struct outhead outhead;
	uint16_t type = relo->or_type;
	if (sectindex < 0 || sectindex >= head->oh_nsect)
		fatal("relocation section out of range");
	if (relo->or_nami > head->oh_nname)
		fatal("invalid relocation symbol index");
	if ((type & RELSZ) == RELO8 && !wide_objects)
		fatal("RELO8 requires a wide object");
	char* slot = emit + (relo->or_addr - off);

	if (wide_objects)
	{
		/* Slot arithmetic is modulo the slot width, not the container width.
		 * The stored PC-relative addend already accounts for or_addr. */
		bool full_slot = (type & RELSZ) == RELO8;
		uint64_t value = full_slot ? read8(slot, type) : getvalu(slot, type);
		uint64_t delta = 0;
		if (relo->or_nami < head->oh_nname)
			relocation_delta(relo, names, &delta);
		value += delta;
		if (type & RELPC)
			value -= (uint64_t)relorig[sectindex].org_size + outsect[sectindex].os_base;
		if (full_slot)
			write8(slot, type, value);
		else
			putvalu((uint32_t)value, slot, type);
		return; /* Wide links don't retain relocation records yet. */
	}
	uint32_t realaddress = outsect[sectindex].os_base + relo->or_addr + relorig[sectindex].org_size;

	/*
	 * Pick up previous value at location to be relocated.
	 */
	valu = getvalu(slot, type);
	/* These signed branch addends are stored as uint32_t by getvalu().
	 * Recover the sign before adding the symbol and checking the range. */
	if (signed_branch(type) && valu > INT32_MAX)
		valu -= INT64_C(1) << 32;
	/*
	 * An 8051 AJMP/ACALL holds 11 bits of its target. The assembler only
	 * allows a target in the same section and the same 2 KB page (counted
	 * from the section start), so the rest is the instruction's own page.
	 */
	if ((relo->or_type & RELSZ) == RELO8051A)
		valu |= (relo->or_addr + 2) & ~0x7ffL;
	debug(
	    "read relocation from 0x%08lx type 0x%x value 0x%08lx symbol %u\n",
	    (unsigned long)realaddress, relo->or_type, (unsigned long)valu, relo->or_nami);

	/*
	 * Or_nami is an index in the name table of the considered module.
	 * The name of which it is an index can be:
	 *	- an undefined external or a common name
	 *	- a section name
	 *	- the first name outside! the name table (argh)
	 */
	if (relo->or_nami < head->oh_nname)
	{
		/* First two cases. */
		uint64_t delta;
		relo->or_nami = relocation_delta(relo, names, &delta);
		valu += (int64_t)delta;
	}
	else
	{
		/*
		 * Third case: it is absolute. The relocation of absolute
		 * names is always 0. We only need to change the index.
		 */
		relo->or_nami = NLocals + NGlobals + outhead.oh_nsect;
	}

	/*
	 * If relocation is pc-relative, we had to update the value by
	 * the change in distance between the referencING and referencED
	 * section. We already added the origin of the referencED section;
	 * now we subtract the origin of the referencING section.
	 */
	if (relo->or_type & RELPC)
		valu -= (int64_t)relorig[sectindex].org_size + outsect[sectindex].os_base;

	/* AVR uses the target addend alone until the final link. ARM and
	 * Thumb already account for the PC in their RELPC addends. Check
	 * partial links too, since the next link reads the field back. */
	if ((type & RELSZ) == RELOAVR13 || (type & RELSZ) == RELOAVR7)
	{
		int bits = (type & RELSZ) == RELOAVR13 ? 12 : 7;

		if (!(flagword & RFLAG))
			valu -= (int64_t)realaddress + 2;
		if ((valu & 1) || valu < -(1L << bits) || valu > (1L << bits) - 2)
			fatal("avr %s at 0x%lx: offset 0x%lx is outside "
			      "the %d-bit word range",
			    bits == 12 ? "rjmp/rcall" : "branch",
			    (unsigned long)realaddress, (unsigned long)valu,
			    bits);
	}
	if ((type & RELSZ) == RELOARM && (valu < -33554432L || valu > 33554428L))
		fatal("ARM branch at 0x%lx: offset 0x%lx is outside +/-32 MB",
		    (unsigned long)realaddress, (unsigned long)valu);
	if ((type & RELSZ) == RELOTHUMBBL)
	{
		/* Strip the Thumb state bit on function addresses. */
		valu &= ~INT64_C(1);
		if ((realaddress & 1) || valu < -16777216L || valu > 16777214L)
			fatal("thumb bl at 0x%lx: offset 0x%lx is outside +/-16 MB or unaligned",
			    (unsigned long)realaddress, (unsigned long)valu);
	}

	/* The final 8051 target must still be in the instruction's page. */
	if ((relo->or_type & RELSZ) == RELO8051A && !(flagword & RFLAG)
	    && ((valu ^ (realaddress + 2)) & 0xf800))
		fatal("ajmp/acall at 0x%lx: target 0x%lx is outside its 2 KB page",
		    (unsigned long)realaddress, (unsigned long)valu);

	/*
	 * Now put the value back.
	 */
	debug(
	    "written fixed up relocation to 0x%08lx type 0x%x value 0x%08lx\n",
	    (unsigned long)realaddress, relo->or_type, (unsigned long)valu, 0);
	putvalu((uint32_t)valu, slot, type);

	/*
	 * We must change the offset within the section of the value to be
	 * relocated to its offset in the new section. `Or_addr' must again be
	 * in the normal part, of course.
	 */
	relo->or_addr += relorig[sectindex].org_size;
}
