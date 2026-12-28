/* Bounded v3 reader shared by the frozen --wide fixture runner and the
 * opt-in --wide-shared interpreter. Neither enters legacy init(). */
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "local.h"
#include "em_spec.h"
#include "as_spec.h"
#include "int_io.h"
#include "opcode.h"
#include "global.h"
#include "proctab.h"
#include "wide.h"

#define WORD_BYTES  4
#define PTR_BYTES   8
#define MAX_SEGMENT (1024 * 1024)
#define MAX_STACK   4096
#define MAX_PROCS   32

struct image
{
	unsigned char* text;
	unsigned char* data;
	size_t text_size;
	size_t data_size;
	size_t proc_count;
	size_t entry;
	struct proc procs[MAX_PROCS];
};

static uint64_t load_le(const unsigned char* src, size_t width)
{
	uint64_t value = 0;
	while (width)
		value = (value << 8) | src[--width];
	return value;
}

static void store_le(unsigned char* dst, size_t width, uint64_t value)
{
	while (width--)
	{
		*dst++ = (unsigned char)value;
		value >>= 8;
	}
}

static void read_bytes(FILE* fp, unsigned char* dst, size_t count)
{
	if (fread(dst, 1, count, fp) != count)
		fatal("EM44W: truncated loadfile or read error");
}

static uint64_t read_le(FILE* fp, size_t width)
{
	unsigned char bytes[PTR_BYTES];
	read_bytes(fp, bytes, width);
	return load_le(bytes, width);
}

static void read_data(FILE* fp, const struct image* im, size_t records)
{
	size_t pos = 0, previous = 0;
	for (size_t i = 0; i < records; ++i)
	{
		unsigned type = (unsigned)read_le(fp, 1);
		uint64_t count;
		size_t bytes, unit;

		if (type == 0)
		{
			count = read_le(fp, PTR_BYTES);
			if (!previous || !count || count > (im->data_size - pos) / previous)
				fatal("EM44W: data repetition exceeds segment or has no previous descriptor");
			while (count--)
			{
				memcpy(im->data + pos, im->data + pos - previous, previous);
				pos += previous;
			}
			previous = 0;
			continue;
		}

		count = read_le(fp, 1);
		switch (type)
		{
			case 1:
			case 3:
				unit = WORD_BYTES;
				break;
			case 2:
				unit = 1;
				break;
			case 4:
				unit = PTR_BYTES;
				break;
			case 6:
			case 7:
				if (count != 1 && count != 2 && count != 4)
					fatal("EM44W: invalid data integer width");
				unit = 1;
				break;
			default:
				fatal("EM44W: unsupported data descriptor %u", type);
				return;
		}
		bytes = (size_t)count * unit; /* count is one byte */
		if (!bytes || bytes > im->data_size - pos)
			fatal("EM44W: invalid data descriptor size");
		if (type == 1)
			memset(im->data + pos, 0, bytes);
		else if (type == 4)
		{
			for (size_t j = 0; j < bytes; j += PTR_BYTES)
			{
				uint64_t offset = read_le(fp, PTR_BYTES);
				/* Type 4 is an image relocation; type 2 may carry any slot bits. */
				if (offset >= im->data_size)
					fatal("EM44W: invalid image data pointer");
				store_le(im->data + pos + j, PTR_BYTES, offset);
			}
		}
		else
			read_bytes(fp, im->data + pos, bytes);
		pos += bytes;
		previous = bytes;
	}
	if (pos != im->data_size)
		fatal("EM44W: data descriptors do not fill segment");
}

static void set_procedure_extents(struct image* im)
{
	struct proc* by_text[MAX_PROCS];

	/* Sort a separate view, not the records indexed by CAL and ENTRY.
	 * Insertion sort is bounded by the small procedure count cap. */
	for (size_t i = 0; i < im->proc_count; ++i)
	{
		struct proc* pr = &im->procs[i];
		size_t j = i;
		while (j > 0 && by_text[j - 1]->pr_ep > pr->pr_ep)
		{
			by_text[j] = by_text[j - 1];
			--j;
		}
		by_text[j] = pr;
	}
	if (by_text[0]->pr_ep != 0)
		fatal("EM44W shared: no procedure starts at text offset zero");
	for (size_t i = 1; i < im->proc_count; ++i)
	{
		if (by_text[i - 1]->pr_ep == by_text[i]->pr_ep)
			fatal("EM44W shared: duplicate procedure text offset");
		by_text[i - 1]->pr_ff = by_text[i]->pr_ep;
	}
	by_text[im->proc_count - 1]->pr_ff = (ptr)im->text_size;
}

static struct image read_image(FILE* fp, int shared)
{
	uint64_t flags, unresolved, version, word, pointer, reserved1, reserved2;
	uint64_t nt, nd, np, entry, lines, sz, locals, start;
	struct image im = {0};

	if (read_le(fp, 2) != as_magic)
		fatal("EM44W: bad loadfile magic");
	flags = read_le(fp, 2);
	unresolved = read_le(fp, 2);
	version = read_le(fp, 2);
	word = read_le(fp, 2);
	pointer = read_le(fp, 2);
	reserved1 = read_le(fp, 2);
	reserved2 = read_le(fp, 2);
	if (version != VERSION || word != WORD_BYTES || pointer != PTR_BYTES)
		fatal("EM44W: requires a version %d 4/8 loadfile", VERSION);
	if (flags != 1 || unresolved)
		fatal("EM44W: unsupported loadfile flags or unresolved references");
	if (reserved1 || reserved2)
		fatal("EM44W: nonzero reserved field");

	nt = read_le(fp, PTR_BYTES);
	nd = read_le(fp, PTR_BYTES);
	np = read_le(fp, PTR_BYTES);
	entry = read_le(fp, PTR_BYTES);
	lines = read_le(fp, PTR_BYTES);
	sz = read_le(fp, PTR_BYTES);
	reserved1 = read_le(fp, PTR_BYTES);
	reserved2 = read_le(fp, PTR_BYTES);
	if (reserved1 || reserved2)
		fatal("EM44W: nonzero reserved field");
	if (nt > UINT32_MAX || sz > UINT32_MAX || nt + sz > UINT32_MAX)
		fatal("EM44W: text plus data exceeds 32-bit image limit");
	if (!nt || nt % WORD_BYTES || nt > MAX_SEGMENT || sz < WORD_BYTES + PTR_BYTES || sz % WORD_BYTES
	    || sz > MAX_SEGMENT || !nd || nd > sz)
		fatal("EM44W: invalid or unsupported segment sizes or descriptor count");
	if (!shared && (np != 1 || entry != 0 || lines != 0))
		fatal("EM44W: requires one entry procedure and no line table");
	if (!np || np > MAX_PROCS || entry >= np || lines != 0)
		fatal("EM44W shared: invalid procedure count, entry or line table");

	/* Bounded segments and at most sz descriptors (each <= 9 wire bytes
	 * per expanded byte) also bound the serialized file below UINT32_MAX. */
	im.text_size = (size_t)nt;
	im.data_size = (size_t)sz;
	im.text = malloc(im.text_size);
	im.data = malloc(im.data_size);
	if (!im.text || !im.data)
		fatal("EM44W: cannot allocate loadfile segments");
	read_bytes(fp, im.text, im.text_size);
	read_data(fp, &im, (size_t)nd);
	im.proc_count = (size_t)np;
	im.entry = (size_t)entry;
	for (size_t i = 0; i < im.proc_count; ++i)
	{
		locals = read_le(fp, PTR_BYTES);
		start = read_le(fp, PTR_BYTES);
		if (!shared && (locals != 0 || start != 0))
			fatal("EM44W: unsupported procedure: expected zero locals and text offset");
		if (locals > MAX_SEGMENT || locals % WORD_BYTES)
			fatal("EM44W shared: invalid procedure local area");
		if (start >= nt)
			fatal("EM44W shared: invalid procedure text offset");
		im.procs[i].pr_nloc = (size)locals;
		im.procs[i].pr_ep = (ptr)start;
	}
	if (shared)
		set_procedure_extents(&im);
	if (getc(fp) != EOF)
		fatal("EM44W: trailing bytes in loadfile");
	if (ferror(fp))
		fatal("EM44W: loadfile read error");
	return im;
}

static const unsigned char* data_at(const struct image* im, uint64_t addr, size_t width)
{
	/* No addition of an unchecked address (UINT64_MAX could wrap). */
	if (addr % WORD_BYTES || addr > im->data_size || width > im->data_size - addr)
		fatal("EM44W: invalid data address");
	return im->data + (size_t)addr;
}

/* Instruction operands, unlike the image records, are big-endian. */
static uint64_t text_be(const struct image* im, size_t* pc, size_t width)
{
	uint64_t value = 0;
	if (width > im->text_size - *pc)
		fatal("EM44W: truncated instruction");
	while (width--)
		value = (value << 8) | im->text[(*pc)++];
	return value;
}

static uint64_t pop(const unsigned char* stack, size_t* used, size_t width)
{
	if (*used < width)
		fatal("EM44W: operand stack underflow");
	*used -= width;
	return load_le(stack + *used, width);
}

static void push(unsigned char* stack, size_t* used, uint64_t value, size_t width)
{
	if (width > MAX_STACK - *used)
		fatal("EM44W: operand stack overflow");
	store_le(stack + *used, width, value);
	*used += width;
}

static int execute(const struct image* im)
{
	/* Only straight-line, read-only instructions, with no accessible frame
	 * or runtime state. The regular VM cannot be reached from this decoder. */
	unsigned char stack[MAX_STACK];
	size_t pc = 0, used = 0;
	while (pc < im->text_size)
	{
		uint64_t addr, rhs, lhs;
		unsigned opcode = (unsigned)text_be(im, &pc, 1);
		if (opcode == TERTIARY)
			opcode = TERT_BASE + (unsigned)text_be(im, &pc, 1);
		else if (opcode == SECONDARY)
			opcode = SEC_BASE + (unsigned)text_be(im, &pc, 1);
		/* Real interpreter opcode forms from etc/ip_spec.t. */
		switch (opcode)
		{
			case 137: /* lde w2 */
				addr = text_be(im, &pc, 2);
				if (addr > INT16_MAX)
					fatal("EM44W: invalid data address");
				goto load_double;
			case 138: /* lde sw */
				addr = text_be(im, &pc, 1);
				goto load_double;
			case TERT_BASE + 4: /* lde w4 */
				addr = text_be(im, &pc, 4);
				if (addr > INT32_MAX)
					fatal("EM44W: invalid data address");
			load_double:
				addr *= WORD_BYTES;
				push(stack, &used, load_le(data_at(im, addr, PTR_BYTES), PTR_BYTES), PTR_BYTES);
				break;
			case 99: /* cmp */
				rhs = pop(stack, &used, PTR_BYTES);
				lhs = pop(stack, &used, PTR_BYTES);
				push(stack, &used, lhs > rhs ? 1 : lhs < rhs ? UINT32_MAX : 0, WORD_BYTES);
				break;
			case 169: /* loi 4 (mini) */
				addr = pop(stack, &used, PTR_BYTES);
				push(stack, &used, load_le(data_at(im, addr, WORD_BYTES), WORD_BYTES), WORD_BYTES);
				break;
			case 198: /* ret 4 (mini) */
				lhs = pop(stack, &used, WORD_BYTES);
				if (used || im->text_size - pc >= WORD_BYTES)
					fatal("EM44W: expected one result word and only text padding after ret");
				while (pc < im->text_size)
					if (text_be(im, &pc, 1))
						fatal("EM44W: nonzero text padding after ret");
				return (int)(lhs & UINT64_C(255));
			default:
				fatal("EM44W: unsupported opcode %u", opcode);
		}
	}
	fatal("EM44W: missing ret 4");
	return 1;
}

static int run_image(const char* file, int shared, int argc, char** argv)
{
	FILE* fp = fopen(file, "rb");
	struct image im;
	int result;
	if (!fp)
		fatal("Cannot open loadfile '%s'", file);
	im = read_image(fp, shared);
	fclose(fp);
	result = shared ? run_wide_shared(im.text, im.text_size, im.data, im.data_size, im.procs,
	                      im.proc_count, im.entry, argc, argv) : execute(&im);
	free(im.data);
	free(im.text);
	return result;
}

int em_int_wide(const char* file)
{
	return run_image(file, 0, 0, NULL);
}

int em_int_wide_shared(int argc, char** argv)
{
	/* The existing guest address and matching host offset use long. Do not
	 * narrow the v3 records or the high stack window on a 32-bit-long host. */
	if (ULONG_MAX != UINT64_MAX)
		fatal("EM44W shared: requires 64-bit host long");
	return run_image(argv[0], 1, argc, argv);
}
