#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#include <stdarg.h>
#include <errno.h>
#include <string.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <poll.h>
#include "x86emu.h"

static uint8_t ram[1025*1024];
static int floppy_fd;
static X86EMU_intrFuncs intr_funcs[256];
static int keyboard_byte = -1;

void printk(const char* format, ...)
{
	va_list ap;
	va_start(ap, format);
	vfprintf(stderr, format, ap);
	va_end(ap);
}

static void unknown_interrupt_cb(int num)
{
	printk("unknown interrupt 0x%02x\n", num);
	exit(1);
}

static void ignored_interrupt_cb(int num)
{
	M.x86.R_AX = 0;
}

static void int10_cb(int num)
{
	switch (M.x86.R_AH)
	{
		case 0x0e: /* print char al */
			putchar(M.x86.R_AL);
			fflush(stdout);
			break;

		default:
			printk("unknown int10 service 0x%02x\n", M.x86.R_AH);
			exit(1);
	}
}

/* A host byte is a BIOS keyboard character. Status retains the character
 * until AH=0 consumes it; a closed empty pipe is not a fabricated NUL key. */
static void keyboard_fill(int blocking)
{
	unsigned char byte;
	ssize_t count;
	struct pollfd input = { 0, POLLIN, 0 };
	int ready;
	if (keyboard_byte >= 0) return;
	for (;;) {
		do { ready = poll(&input, 1, blocking ? -1 : 0); } while (ready < 0 && errno == EINTR);
		if (ready < 0) {
			printk("pc86emu: keyboard poll failed: %s\n", strerror(errno));
			exit(1);
		}
		if (!ready || !(input.revents & POLLIN)) {
			if (!blocking) return;
			printk("pc86emu: keyboard input exhausted\n");
			exit(1);
		}
		do { count = read(0, &byte, 1); } while (count < 0 && errno == EINTR);
		if (count == 1) {
			keyboard_byte = byte == '\n' ? '\r' : byte;
			return;
		}
		if (count < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
			if (blocking) continue;
			return;
		}
		if (!blocking && count == 0) return;
		printk("pc86emu: keyboard input exhausted\n");
		exit(1);
	}
}

static void int16_cb(int num)
{
	switch (M.x86.R_AH) {
	case 0:
		keyboard_fill(1);
		M.x86.R_AX = keyboard_byte;
		keyboard_byte = -1;
		break;
	case 1:
		keyboard_fill(0);
		if (keyboard_byte < 0) SET_FLAG(F_ZF);
		else {
			CLEAR_FLAG(F_ZF);
			M.x86.R_AX = keyboard_byte;
		}
		break;
	default:
		printk("unknown int16 service 0x%02x\n", M.x86.R_AH);
		exit(1);
	}
}

static void int13_cb(int num)
{
	if (M.x86.R_DL != 0)
	{
		/* unknown disk */
		M.x86.R_AX = 1;
		return;
	}

	switch (M.x86.R_AH)
	{
		case 0x02: /* read sector */
		{
			/* On entry:
			 *   al: number of sectors
			 *   bx: address
			 *   ch: track
			 *   cl: sector
			 *   dh: head number
			 *   dl: disk
			 */
			uint8_t count = M.x86.R_AL;
			uint32_t address = (M.x86.R_DS << 4) + M.x86.R_BX;
			uint8_t sector = M.x86.R_CL;
			uint8_t track = M.x86.R_CH;
			uint8_t head = M.x86.R_DH;
			uint32_t lba = track*18*2 + head*18 + (sector-1);
			//printf("CHS %d.%d.%d -> lba 0x%x\n", track, head, sector, lba);
			pread(floppy_fd, &ram[address], count*512, lba*512);
			M.x86.R_AX = 0;
			CLEAR_FLAG(F_CF);
		}

		case 0x08: /* probe disk al */
			M.x86.R_AX = 0;
			M.x86.R_CL = 18; /* maximum sector number */
			M.x86.R_DH = 1; /* maximum head number */
			/* there's other stuff we should set as well */
			break;

		default:
			printk("unknown int13 service 0x%02x\n", M.x86.R_AH);
			exit(1);
	}
}

int main(int argc, const char* argv[])
{
	int i;

	if (argc != 2)
	{
		printk("syntax: pc86emu <fdimage.img>\n");
		exit(1);
	}

	floppy_fd = open(argv[1], O_RDONLY);
	if (floppy_fd == -1)
	{
		printk("could not open disk image: %s\n", strerror(errno));
		exit(1);
	}

	/* Initialise the processor. */

	M.mem_base = (uintptr_t) ram;
    M.mem_size = sizeof(ram);

	/* Load the boot sector at 0x07c0:0000. */

	for (i=0; i<512; i++)
	{
		uint8_t b;
		read(floppy_fd, &b, 1);
		wrb(0x7c00 + i, b);
	}

	/* Initialise. */

	for (i=0; i<256; i++)
		intr_funcs[i] = unknown_interrupt_cb;
	intr_funcs[0x10] = int10_cb;
	intr_funcs[0x13] = int13_cb;
	intr_funcs[0x14] = ignored_interrupt_cb; /* serial port stuff */
	intr_funcs[0x16] = int16_cb;

	//M.x86.debug = DEBUG_TRACE_F|DEBUG_STEP_F|DEBUG_DECODE_F;
	M.x86.debug = 0;
	M.x86.R_CS = 0x07c0;
	M.x86.R_IP = 0x0000;
	M.x86.R_DL = 0; /* boot drive */
	X86EMU_setupIntrFuncs(intr_funcs);
	X86EMU_exec();

	return 0;
}

