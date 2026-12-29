/* Each ip_spec.t line describes a range in one 256-entry opcode table. */
#ifndef ACK_SWITCH_READSPEC_H
#define ACK_SWITCH_READSPEC_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct opcode
{
	char line[256];
	unsigned number;
	char *mnem, *flags, *base;
	int first, count;
};

static int in(const char* flags, char c)
{
	return strchr(flags, c) != NULL;
}

static void bad_opcode(const char* path, unsigned number, const char* message)
{
	fprintf(stderr, "%s:%u: %s\n", path, number, message);
	exit(EXIT_FAILURE);
}

static int opcode_number(const char* field, const char* path, unsigned number)
{
	char* end;
	long value;

	if (!field)
		bad_opcode(path, number, "missing opcode field");
	value = strtol(field, &end, 10);
	if (end == field || *end || value < 0 || value > 256)
		bad_opcode(path, number, "invalid opcode number");
	return (int)value;
}

static int read_opcode(FILE* input, const char* path, struct opcode* op)
{
	const char* space = " \t\r\n\v\f";
	while (fgets(op->line, sizeof(op->line), input))
	{
		const char* f;
		int kinds = 0;
		op->number++;
		if (!strchr(op->line, '\n') && !feof(input))
			bad_opcode(path, op->number, "opcode line too long");
		op->mnem = strtok(op->line, space);
		if (!op->mnem)
			continue;
		if (strlen(op->mnem) != 3 || strspn(op->mnem, "abcdefghijklmnopqrstuvwxyz") != 3)
			bad_opcode(path, op->number, "invalid mnemonic");
		op->flags = strtok(NULL, space);
		if (!op->flags)
			bad_opcode(path, op->number, "missing opcode flags");
		for (f = op->flags; *f; f++)
		{
			if (!in("-ms2u4eNPwo", *f) || in(f + 1, *f))
				bad_opcode(path, op->number, "invalid or duplicate opcode flag");
			kinds += in("-ms2u4", *f);
		}
		if (kinds != 1 || (in(op->flags, 'N') && in(op->flags, 'P')))
			bad_opcode(path, op->number, "invalid opcode flag combination");

		op->count = 1;
		if (in(op->flags, 'm') || in(op->flags, 's'))
			op->count = opcode_number(strtok(NULL, space), path, op->number);
		op->first = opcode_number(strtok(NULL, space), path, op->number);
		if (op->count == 0 || op->first + op->count > 256)
			bad_opcode(path, op->number, "invalid opcode range");
		if (strtok(NULL, space))
			bad_opcode(path, op->number, "extra opcode field");
		op->base = in(op->flags, 'e') ? "SEC_BASE"
		         : in(op->flags, '4') ? "TERT_BASE" : "PRIM_BASE";
		return 1;
	}
	if (ferror(input))
		bad_opcode(path, op->number + 1, "cannot read opcode table");
	return 0;
}

#endif
