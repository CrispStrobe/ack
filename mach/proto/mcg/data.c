#include "mcg.h"
#include <ctype.h>

static struct symbol* pending;
static int current_section = SECTION_UNKNOWN;

/* With DROP_SWITCH_DESCRIPTORS, the text of all constants is held back, in
 * order, until all code has been generated. A labelled one is left out if
 * nothing refers to it.
 * That is the fate of a descriptor that csa or csb turned into compares. */

struct constant
{
    struct symbol* symbol; /* NULL if it has no label */
    bool names_procedure;
    char* text;
    size_t length;
};

static ARRAYOF(struct constant) constants;
static struct constant* held;

static void emit(const char* fmt, ...)
{
    va_list ap;
    int length;

    va_start(ap, fmt);
    if (!held)
        vfprintf(outputfile, fmt, ap);
    else
    {
        va_list ap2;

        va_copy(ap2, ap);
        length = vsnprintf(NULL, 0, fmt, ap2);
        va_end(ap2);

        held->text = realloc(held->text, held->length + length + 1);
        if (!held->text)
            fatal("out of memory");
        vsnprintf(held->text + held->length, length + 1, fmt, ap);
        held->length += length;
    }
    va_end(ap);
}

/* Every label that a .data word refers to.  A switch descriptor block holds
 * the addresses of its case targets, and those names must still resolve even
 * if the case target turned out to be a block that the trivial-block pass
 * merged away. */

struct reference
{
    const char* name;
    struct constant* from; /* the held constant with the word, or NULL */
};

static ARRAYOF(struct reference) references;

/* Two names stand for one object. */
bool data_has_aliases = false;

static void note_referenced_label(const char* name)
{
    struct reference* reference;
    int i;

    for (i=0; i<references.count; i++)
        if (references.item[i]->from == held
            && strcmp(references.item[i]->name, name) == 0)
            return;

    reference = calloc(1, sizeof(*reference));
    if (!reference)
        fatal("out of memory");
    reference->name = strdup(name);
    reference->from = held;
    array_append(&references, reference);
}

bool data_label_referenced(const char* name)
{
    int i;

    for (i=0; i<references.count; i++)
        if (strcmp(references.item[i]->name, name) == 0)
            return true;

    return false;
}

/* Nothing refers to a private constant: the descriptor of a switch that has
 * become compares, or of one in code that has been removed, whose case labels
 * no longer exist. */
static bool is_unused(struct constant* constant)
{
    struct symbol* symbol = constant->symbol;

    return symbol && !constant->names_procedure && !symbol->is_used && !symbol->is_exported
        && !data_label_referenced(symbol->name);
}

/* Valid when all code has been generated. */
bool data_label_needed(const char* name)
{
    int i;

    for (i=0; i<references.count; i++)
        if (strcmp(references.item[i]->name, name) == 0
            && !(references.item[i]->from && is_unused(references.item[i]->from)))
            return true;

    return false;
}

void data_label(const char* label)
{
    struct symbol* sym = symbol_get(label);
    if (sym->is_defined)
        fatal("label '%s' defined twice", sym->name);

    if (pending)
    {
        /* The alias needs its target, whatever uses the target itself. */
        note_referenced_label(pending->name);
        data_has_aliases = true;
        fprintf(outputfile, "%s = %s\n",
            platform_label(label), platform_label(pending->name));
    }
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

/* Start holding a constant, or stop at anything else.  An unlabelled constant
 * belongs to the constant before it, if one directly precedes it. */
static void hold_constant(bool is_ro)
{
#ifdef MCGG_OPTION_DROP_SWITCH_DESCRIPTORS
	if (is_ro && held && !pending)
		return;
	if (is_ro)
	{
		held = calloc(1, sizeof(*held));
		if (!held)
			fatal("out of memory");
		held->symbol = pending;
		if (!pending)
			current_section = SECTION_UNKNOWN;
		array_append(&constants, held);
	}
	else if (held)
	{
		held = NULL;
		current_section = SECTION_UNKNOWN;
	}
#else
	(void)is_ro;
#endif
}

/* The word just written is the name of a procedure. cem's -F puts one in a
 * constant of its own so that the linker looks for it. */
void data_names_procedure(void)
{
    if (held)
        held->names_procedure = true;
}

void data_write_constants(void)
{
	int i;

	held = NULL;
	for (i=0; i<constants.count; i++)
	{
		struct constant* constant = constants.item[i];

		if (is_unused(constant))
			continue;
		fputs(constant->text, outputfile);
	}
}

/* A backend whose loads cannot reach .rom (AVR reads flash only with LPM)
 * sets CONSTANTS_IN_DATA; its startup code copies them to RAM. */
static int constant_section(bool is_ro)
{
	hold_constant(is_ro);
#ifdef MCGG_OPTION_CONSTANTS_IN_DATA
	return SECTION_DATA;
#else
	return is_ro ? SECTION_ROM : SECTION_DATA;
#endif
}

static void align_to(int alignment)
{
	emit("\t.align %d\n", alignment);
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
		emit("\n.sect %s\n", section_to_str(desired_section));
		align_to(alignment);
		current_section = desired_section;
	}
	if (pending)
	{
        emit("%s:\n", platform_label(pending->name));
        pending = NULL;
    }
}

static void emit_header(int desired_section)
{
	emit_header_aligned(desired_section, (int)EM_wordsize);
}

static void writehex(long long data, int size)
{
    if (data < 0)
        emit("-0x%0*llx", size*2, -(unsigned long long)data);
    else
        emit("0x%0*llx", size*2, (unsigned long long)data);
}

void data_int(long long data, size_t size, bool is_ro)
{
	bool had_pending = (pending != NULL);

	emit_header(constant_section(is_ro));
    assert((size == 1) || (size == 2) || (size == 4) || (size == 8));
    if (!had_pending && size >= (size_t)EM_wordsize)
        align_to_word();
    emit("\t.data%ld ", size);
    writehex(data, size);
    emit("\n");
}


void data_float(const char* data, size_t size, bool is_ro)
{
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
    emit("\t.dataf%u \"%s\"\n", (unsigned)size, data);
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
            emit("\t.ascii \"");
            while (start < p)
            {
                if ((*start == '\\') || (*start == '"'))
                    emit("\\");
                emit("%c", *start);
                start++;
            }
            emit("\"\n");
        }

        while ((p < end) && !istext(*p))
            p++;

        if (start < p)
        {
            bool first = true;

            emit("\t.data1 ");
            while (start < p)
            {
                if (!first)
                    emit(", ");
                writehex(*start, 1);
                start++;
                first = false;
            }
            emit("\n");
        }
    }

    for (size_t zeroes = 0; zeroes < (size - datalen); zeroes++)
        emit("\t.data1 0\n");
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
    emit("	.data%d %s+%ld\n",
        EM_pointersize, platform_label(label), offset);
}

void data_bss(arith size, int init)
{
    int alignment = size >= 8 && 8 > (int)EM_wordsize ? 8 : (int)EM_wordsize;

    if (init != 0)
        fatal("non-zero-initialised bss not supported");

    hold_constant(false);
    emit_header_aligned(SECTION_BSS, alignment);
    emit("\t.space %ld\n", size);
}

/* vim: set sw=4 ts=4 expandtab : */
