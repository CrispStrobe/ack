#include "mcg.h"
#include <ctype.h>

static struct symbol* pending;
static int current_section = SECTION_UNKNOWN;

/* Every label that a .data word refers to.  A switch descriptor block holds
 * the addresses of its case targets, and those names must still resolve even
 * if the case target turned out to be a block that the trivial-block pass
 * merged away. */

static ARRAYOF(char) referenced_labels;

static void note_referenced_label(const char* name)
{
    int i;

    for (i=0; i<referenced_labels.count; i++)
        if (strcmp(referenced_labels.item[i], name) == 0)
            return;

    array_append(&referenced_labels, strdup(name));
}

bool data_label_referenced(const char* name)
{
    int i;

    for (i=0; i<referenced_labels.count; i++)
        if (strcmp(referenced_labels.item[i], name) == 0)
            return true;

    return false;
}

void data_label(const char* label)
{
    struct symbol* sym = symbol_get(label);
    if (sym->is_defined)
        fatal("label '%s' defined twice", sym->name);

	if (pending)
        fprintf(outputfile, "%s = %s\n",
            platform_label(label), platform_label(pending->name));
    else
    {
        pending = sym;
        pending = symbol_get(label);
        pending->is_defined = true;
    }
}

static const char* section_to_str(int section)
{
	switch (section)
	{
		case SECTION_ROM:		return ".rom";
		case SECTION_DATA:		return ".data";
		case SECTION_BSS:		return ".bss";
		case SECTION_TEXT:		return ".text";
		default:             	return "unknown";
	}
}

/* A backend whose loads cannot reach .rom (AVR reads flash only with LPM)
 * sets CONSTANTS_IN_DATA; its startup code copies them to RAM. */
static int constant_section(bool is_ro)
{
#ifdef MCGG_OPTION_CONSTANTS_IN_DATA
	(void)is_ro;
	return SECTION_DATA;
#else
	return is_ro ? SECTION_ROM : SECTION_DATA;
#endif
}

static void align_to(int alignment)
{
	fprintf(outputfile, "\t.align %d\n", alignment);
}

static void align_to_word(void)
{
	align_to((int)EM_wordsize);
}

static void emit_header_aligned(int desired_section, int alignment)
{
	if (pending)
	{
		if (pending->section == SECTION_UNKNOWN)
			pending->section = desired_section;
		else if (pending->section != desired_section)
			fatal("label '%s' can't change sections", pending->name);

	}
	/* EM fragments do not need a leading label. In particular, anonymous
	 * constants may precede the first named datum or follow a BSS/HOL block. */
	if (pending || current_section != desired_section)
	{
		fprintf(outputfile, "\n.sect %s\n", section_to_str(desired_section));
		align_to(alignment);
		current_section = desired_section;
	}
	if (pending)
	{
        fprintf(outputfile, "%s:\n", platform_label(pending->name));
        pending = NULL;
    }
}

static void emit_header(int desired_section)
{
	emit_header_aligned(desired_section, (int)EM_wordsize);
}

static void writehex(arith data, int size)
{
    if (data < 0)
        fprintf(outputfile, "-0x%0*lx", size*2, -data); 
    else
        fprintf(outputfile, "0x%0*lx", size*2, data);
}

void data_int(arith data, size_t size, bool is_ro)
{
	bool had_pending = (pending != NULL);

	emit_header(constant_section(is_ro));
    assert((size == 1) || (size == 2) || (size == 4) || (size == 8));
	if (!had_pending && size >= EM_wordsize)
		align_to_word();
    fprintf(outputfile, "\t.data%ld ", size);
    writehex(data, size);
    fprintf(outputfile, "\n");
}


void data_float(const char* data, size_t size, bool is_ro)
{
    unsigned char buffer[8];
    int i;
	bool had_pending = (pending != NULL);
	int alignment = (int)size > (int)EM_wordsize ? (int)size : (int)EM_wordsize;

	emit_header_aligned(constant_section(is_ro), alignment);
    assert((size == 4) || (size == 8));
	if (!had_pending)
		/* The frontend has already laid out an aggregate's fields and
		 * padding. Aligning an interior double to its size can change
		 * those offsets when the enclosing label is only word-aligned. */
		align_to_word();

    /* Keep canonical inf/nan strings in the floating operand grammar;
     * unquoted alphabetic names remain ordinary assembler identifiers. */
    fprintf(outputfile, "\t.dataf%u \"%s\"\n", (unsigned)size, data);
}

static bool istext(char c)
{
    return isprint(c) && (c != '"');
}

void data_block(const uint8_t* data, size_t datalen, size_t size, bool is_ro)
{
    const uint8_t* start = data;
    const uint8_t* end = data + datalen;
    const uint8_t* p = data;

	emit_header(constant_section(is_ro));

    start = p = data;
    while (p < end)
    {
        while ((p < end) && istext(*p))
            p++;

        if (start < p)
        {
            fprintf(outputfile, "\t.ascii \"");
            while (start < p)
            {
                if ((*start == '\\') || (*start == '"'))
                    fputc('\\', outputfile);
                fputc(*start, outputfile);
                start++;
            }
            fprintf(outputfile, "\"\n");
        }

        while ((p < end) && !istext(*p))
            p++;

        if (start < p)
        {
            bool first = true;

            fprintf(outputfile, "\t.data1 ");
            while (start < p)
            {
                if (!first)
                    fprintf(outputfile, ", ");
                writehex(*start, 1);
                start++;
                first = false;
            }
            fprintf(outputfile, "\n");
        }
    }

    for (size_t zeroes = 0; zeroes < (size - datalen); zeroes++)
        fprintf(outputfile, "\t.data1 0\n");
}

void data_offset(const char* label, arith offset, bool is_ro)
{
	bool had_pending = (pending != NULL);
	int section = constant_section(is_ro);
	int alignment = (int)EM_wordsize;

#ifdef MCGG_OPTION_ALIGN_POINTER_DATA
	/* Align an object's leading pointer without repadding packed fields. */
	if (EM_pointersize > EM_wordsize)
		alignment = (int)EM_pointersize;
#endif

	note_referenced_label(label);

	emit_header_aligned(section, alignment);
	if (!had_pending)
		align_to_word();
    fprintf(outputfile, "	.data%d %s+%ld\n",
        EM_pointersize, platform_label(label), offset);
}

void data_bss(arith size, int init)
{
    int alignment = size >= 8 && 8 > (int)EM_wordsize ? 8 : (int)EM_wordsize;

    if (init != 0)
        fatal("non-zero-initialised bss not supported");

    emit_header_aligned(SECTION_BSS, alignment);
    fprintf(outputfile, "\t.space %ld\n", size);
}

/* vim: set sw=4 ts=4 expandtab : */
