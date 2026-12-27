/*
 * Simple tool to produce an utterly basic ELF executable
 * from an absolute ack.out file. Suitable for operating
 * systems like Linux.
 *
 * Section headers are emitted only for files with symbols.
 *
 * Mostly pinched from the ARM cv (and then rewritten in
 * ANSI C). Which, according to the comment, was pinched
 * from m68k2; therefore I am merely continuing a time-
 * honoured tradition.
 *
 * (I was 10 when the original for this was checked into
 * CVS...)
 *
 * dtrg, 2006-10-17
 */

#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <inttypes.h>
#include <errno.h>
#include <limits.h>
#include <unistd.h>
#include <sys/stat.h>
#include "out.h"

#define ASSERT(x)                                                                                  \
	switch (2)                                                                                     \
	{                                                                                              \
		case 0:                                                                                    \
		case (x):;                                                                                 \
	}

/* Global settings. */

int bigendian = 0;
int elfabi = 3; /* abi = Linux */
int elfmachine = 3; /* machine = EM_386 */
uint32_t elfflags = 0; /* elf processor flags */

/* Header and section table of an ack object file. */

struct outhead outhead;
struct outsect outsect[S_MAX];
struct outname* outname = NULL;
char* stringarea;
uint32_t ack_off_char;
int nstab = 0; /* S_STB symbol count */
int nsym = 0; /* other symbol count */
int nlocal = 0; /* local symbols */

char* outputfile = NULL; /* Name of output file, or NULL */
char* program; /* Name of current program: argv[0] */

FILE* input; /* Input stream */
FILE* output; /* Output stream */
bool output_created = false;

void fatal(const char* s, ...);

static void readf(void* data, size_t size, size_t count)
{
	if (fread(data, size, count, input) != count)
		fatal("failed to read section data.");
}

static void writef(const void* data, size_t size, size_t count)
{
	if (size && count && fwrite(data, size, count, output) != count)
		fatal("output write error");
}

/* Contents of an ELF object file. */

#define ELF_HEADER_SIZE 0x34
#define PROGRAM_HEADER_SIZE 0x20
#define I386_PAGE_SIZE 4096
#define PT_LOAD 1
#define PT_GNU_STACK 0x6474e551
#define PF_R 4
#define PF_W 2
#define PF_X 1
#define SECTION_HEADER_SIZE 0x28
#define STAB_SYMBOL_SIZE 12
#define ELF_SYMBOL_SIZE 16

uint32_t code_offset; /* ELF segment */
uint32_t stab_offset; /* Debugger symbol table */
uint32_t symtab_offset; /* ELF symbol table */
uint32_t strtab_offset; /* String table */
uint32_t shstrtab_offset; /* Section header string table */
uint32_t sh_offset; /* ELF section headers */
uint32_t memory_size; /* Complete PT_LOAD memory span, including the header. */

int sh_count = 0; /* Number of ELF sections */
int shstrtab_nr = 0; /* Section number of .shstrtab */
int shstrtab_size;

const char elf_le_ident_string[] = { 0x7F, 'E', 'L', 'F' };

bool verbose = false;

/* Segment numbers understood by aelflod. */

enum
{
	TEXT = 0,
	ROM,
	DATA,
	BSS,
	NUM_SEGMENTS
};

/*
 * ELF section numbers count up in the order that we write the ELF
 * section headers.  If we have no debugger symbols, we will skip
 * .stab and .stabstr, then subtract 2 from all later numbers.
 */
enum
{
	N_UNDEF = 0,
	N_TEXT,
	N_RODATA,
	N_DATA,
	N_BSS,
	N_STAB,
	N_STABSTR,
	N_SYMTAB,
	N_STRTAB,
	N_SHSTRTAB,
	NUM_ELF_SECTIONS,
};
const char shstrtab[] = "\0.text\0.rodata\0.data\0.bss\0.stab\0.stabstr\0"
                        ".symtab\0.strtab\0.shstrtab";
/* Compiler appends one more "\0". */
const int sh_name[] = {
	/* Index of each name in shstrtab: */
	0, 1, 7, 15, 21, 26, 32, 41, 49, 57,
};

/* Produce an error message and exit. */

void fatal(const char* s, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", program);

	va_start(ap, s);
	vfprintf(stderr, s, ap);
	va_end(ap);

	fprintf(stderr, "\n");

	if (output_created)
	{
		if (output)
			fclose(output);
		unlink(outputfile);
	}
	exit(1);
}

/* Calculate the result of a aligned to b (rounding up if necessary).
 * b must be a power of two. */

uint64_t align(uint64_t a, uint32_t b)
{
	a += b - 1;
	return a & ~((uint64_t)b - 1);
}

int follows(struct outsect* pa, struct outsect* pb)
{
	/* return 1 if pa follows pb */

	return (pa->os_base >= align((uint64_t)pb->os_base + pb->os_size, pa->os_lign));
}

/* Options describe fixed-width ELF fields, not host unsigned longs. */
static uint32_t option_value(const char* text, char option, unsigned bits)
{
	char* end;
	unsigned long long value;
	uint64_t maximum = (UINT64_C(1) << bits) - 1;

	if (text[0] < '0' || text[0] > '9')
		goto invalid;
	if (text[0] == '0' && (text[1] == 'x' || text[1] == 'X') && !text[2])
		goto invalid;
	errno = 0;
	value = strtoull(text, &end, 0);
	if (errno == ERANGE || *end || value > maximum)
		goto invalid;
	return (uint32_t)value;

invalid:
	fatal("invalid value for -%c: expected an unsigned %u-bit integer.", option, bits);
	return 0;
}

static uint32_t file_offset(uint64_t value)
{
	if (value > UINT32_MAX)
		fatal("ELF file size exceeds 32 bits.");
	return (uint32_t)value;
}

/* Convert a symbol's name index from ack.out to ELF. */

uint32_t cvname(struct outname* n)
{
	if (n->on_foff)
	{
		/* ack.out: offset from beginning of file
		 * ELF: index in string table
		 * the + 1 because we prepend a '\0' */
		return n->on_foff - ack_off_char + 1;
	}
	else
		return 0; /* no name */
}

/* Convert a symbol's type and binding from ack.out to ELF. */

int cvinfo(struct outname* n)
{
	int bind, type;

	switch (n->on_type & S_ETC)
	{
		case S_SCT:
			type = 3; /* STT_SECTION */
			break;
		case S_FIL:
		case S_MOD:
			type = 4; /* STT_FILE */
			break;
		default:
			switch (n->on_type & S_TYP)
			{
				case S_MIN + TEXT:
					type = 2; /* STT_FUNC */
					break;
				case S_MIN + ROM:
				case S_MIN + DATA:
				case S_MIN + BSS:
				case S_MIN + NUM_SEGMENTS:
					type = 1; /* STT_OBJECT */
					break;
				default:
					type = 0; /* STT_NOTYPE */
					break;
			}
			break;
	}

	if (n->on_type & S_EXT)
		bind = 1; /* STB_GLOBAL */
	else
		bind = 0; /* STB_LOCAL */

	return (bind << 4) | type;
}

/* Convert a symbol's section index from ack.out to ELF. */

int cvsect(struct outname* n)
{
	switch (n->on_type & S_TYP)
	{
		case S_ABS:
			return 0xfff1; /* SHN_ABS */
		case S_MIN + TEXT:
			return N_TEXT;
		case S_MIN + ROM:
			return N_RODATA;
		case S_MIN + DATA:
			return N_DATA;
		case S_MIN + BSS:
		case S_MIN + NUM_SEGMENTS:
			return N_BSS;
		default:
			return N_UNDEF;
	}
}

/* Writes a byte. */

void emit8(unsigned char value)
{
	writef(&value, 1, 1);
}

/* Writes out 16 and 32 bit words in the appropriate endianness. */

void emit16(unsigned short value)
{
	unsigned char buffer[2];

	if (bigendian)
	{
		buffer[0] = (value >> 8) & 0xFF;
		buffer[1] = (value >> 0) & 0xFF;
	}
	else
	{
		buffer[1] = (value >> 8) & 0xFF;
		buffer[0] = (value >> 0) & 0xFF;
	}

	writef(buffer, 1, sizeof(buffer));
}

void emit32(uint32_t value)
{
	unsigned char buffer[4];

	if (bigendian)
	{
		buffer[0] = (value >> 24) & 0xFF;
		buffer[1] = (value >> 16) & 0xFF;
		buffer[2] = (value >> 8) & 0xFF;
		buffer[3] = (value >> 0) & 0xFF;
	}
	else
	{
		buffer[3] = (value >> 24) & 0xFF;
		buffer[2] = (value >> 16) & 0xFF;
		buffer[1] = (value >> 8) & 0xFF;
		buffer[0] = (value >> 0) & 0xFF;
	}

	writef(buffer, 1, sizeof(buffer));
}

/* Copies the contents of a section from the input stream
 * to the output stream. */

void emits(struct outsect* section)
{
	char buffer[BUFSIZ];
	uint32_t n = section->os_flen;
	while (n > 0)
	{
		int blocksize = (n > BUFSIZ) ? BUFSIZ : n;
		readf(buffer, 1, blocksize);
		writef(buffer, 1, blocksize);
		n -= blocksize;
	}

	/* Zero fill any remaining space. */

	if (section->os_flen != section->os_size)
	{
		uint32_t n = section->os_size - section->os_flen;
		memset(buffer, 0, BUFSIZ);

		while (n > 0)
		{
			int blocksize = (n > BUFSIZ) ? BUFSIZ : n;
			writef(buffer, 1, blocksize);
			n -= blocksize;
		}
	}
}

/* Writes out an ELF program header. */

static void emitphdr(uint32_t type, uint32_t offset, uint32_t address,
    uint32_t filesize, uint32_t memsize, uint32_t flags, uint32_t alignment)
{
	emit32(type);
	emit32(offset);
	emit32(address);
	emit32(0); /* physical address */
	emit32(filesize);
	emit32(memsize);
	emit32(flags);
	emit32(alignment);
}

/* The next few functions write parts of the symbol table. */

void emit_stab(void)
{
	struct outname* n;
	int i;

	for (i = 0; i < outhead.oh_nname; i++)
	{
		n = &outname[i];
		if (n->on_type & S_STB)
		{
			emit32(cvname(n)); /* name index */
			emit8(n->on_type >> 8); /* type */
			emit8(cvsect(n)); /* section */
			emit16(n->on_desc); /* desc */
			emit32(n->on_valu); /* value */
		}
	}
}

void emit_symtab(void)
{
	struct outname* n;
	int i, pass;
	bool global;

	/* ELF .symtab must have local symbols before other symbols.
	 * We emit locals in pass 0, globals in pass 1. */
	for (pass = 0; pass < 2; pass++)
	{
		for (i = 0; i < outhead.oh_nname; i++)
		{
			n = &outname[i];

			/* Don't emit .stab symbol in .symtab. */
			if (n->on_type & S_STB)
				continue;

			global = (n->on_type & S_EXT);
			if ((pass == 0 && !global) || (pass == 1 && global))
			{
				emit32(cvname(n)); /* name index */
				emit32(n->on_valu); /* value */
				emit32(0); /* size = unknown */
				emit8(cvinfo(n)); /* info */
				emit8(0); /* other */
				emit16(cvsect(n)); /* section */
			}
		}
	}
}

void emit_strtab(void)
{
	/* We prepend a '\0' because ELF uses offset 0 for symbols
	 * without a name. */
	emit8('\0');
	writef(stringarea, outhead.oh_nchar, 1);
}

void emit_shstrtab(void)
{
	if (nstab)
	{
		writef(shstrtab, sizeof(shstrtab), 1);
	}
	else
	{
		/* Skip .stab and .stabstr */
		int i = sh_name[N_SYMTAB];
		writef(shstrtab, sh_name[N_STAB], 1);
		writef(shstrtab + i, sizeof(shstrtab) - i, 1);
	}
}

/* Writes out an ELF section header. */

void emit_sh(int i)
{
	uint32_t name, type, flags, addr, offset, size, link, info, addralign, entsize;

	/* If no debugger symbols, skip .stab and .stabstr */
	if (nstab == 0 && (i == N_STAB || i == N_STABSTR))
		return;

	name = sh_name[i];
	if (nstab == 0 && i >= N_STAB)
		name -= (sh_name[N_SYMTAB] - sh_name[N_STAB]);

	switch (i)
	{
		case N_TEXT:
		case N_RODATA:
		case N_DATA:
		case N_STAB:
			type = 1; /* SHT_PROGBITS */
			break;
		case N_BSS:
			type = 8; /* SHT_NOBITS */
			break;
		case N_SYMTAB:
			type = 2; /* SHT_SYMTAB */
			break;
		case N_STABSTR:
		case N_STRTAB:
		case N_SHSTRTAB:
			type = 3; /* SHT_STRTAB */
			break;
		default:
			type = 0; /* SHT_NULL */
			break;
	}

	switch (i)
	{
		case N_TEXT:
			flags = 4 | 2; /* SHF_EXECINSTR|SHF_ALLOC */
			addr = outsect[TEXT].os_base;
			offset = code_offset;
			size = outsect[TEXT].os_size;
			addralign = outsect[TEXT].os_lign;
			break;
		case N_RODATA:
			flags = 2; /* SHF_ALLOC */
			addr = outsect[ROM].os_base;
			offset = code_offset + outsect[TEXT].os_size;
			size = outsect[ROM].os_size;
			addralign = outsect[ROM].os_lign;
			break;
		case N_DATA:
			flags = 2 | 1; /* SHF_ALLOC|SHF_WRITE */
			addr = outsect[DATA].os_base;
			offset = code_offset + outsect[TEXT].os_size + outsect[ROM].os_size;
			size = outsect[DATA].os_size;
			addralign = outsect[DATA].os_lign;
			break;
		case N_BSS:
			flags = 2 | 1; /* SHF_ALLOC|SHF_WRITE */
			addr = outsect[BSS].os_base;
			offset = code_offset + outsect[TEXT].os_size + outsect[ROM].os_size
			    + outsect[DATA].os_size;
			size = outsect[BSS].os_size;
			addralign = outsect[BSS].os_lign;
			break;
		default:
			flags = addr = offset = size = addralign = 0;
			break;
	}

	entsize = 0;
	switch (i)
	{
		case N_STAB:
			offset = stab_offset;
			size = STAB_SYMBOL_SIZE * nstab;
			entsize = STAB_SYMBOL_SIZE;
			break;
		case N_SYMTAB:
			offset = symtab_offset;
			size = ELF_SYMBOL_SIZE * nsym;
			entsize = ELF_SYMBOL_SIZE;
			break;
		case N_STABSTR:
		case N_STRTAB:
			/* .stabstr, .strtab share the string area */
			offset = strtab_offset;
			/* the + 1 because we prepend a '\0' */
			size = 1 + outhead.oh_nchar;
			break;
		case N_SHSTRTAB:
			offset = shstrtab_offset;
			size = shstrtab_size;
			break;
	}

	/* Link .stab to .stabstr and .symtab to .strtab */
	switch (i)
	{
		case N_STAB:
			link = N_STABSTR;
			break;
		case N_SYMTAB:
			link = N_STRTAB;
			if (nstab == 0)
				link -= 2;
			break;
		default:
			link = 0;
			break;
	}

	switch (i)
	{
		case N_SYMTAB:
			info = nlocal;
			break;
		default:
			info = 0;
			break;
	}

	emit32(name);
	emit32(type);
	emit32(flags);
	emit32(addr);
	emit32(offset);
	emit32(size);
	emit32(link);
	emit32(info);
	emit32(addralign);
	emit32(entsize);
}

/* Macros from modules/src/object/obj.h */
#define Xchar(ch) ((ch)&0377)
#define uget2(c) (Xchar((c)[0]) | ((unsigned)Xchar((c)[1]) << 8))
#define get4(c) ((uint32_t)uget2(c) | ((uint32_t)uget2((c) + 2) << 16))

/* Read the ack.out file header. */

int rhead(FILE* f, struct outhead* head)
{
	char buf[SZ_HEAD], *c;

	if (fread(buf, sizeof(buf), 1, f) != 1)
		return 0;

	c = buf;
	head->oh_magic = uget2(c);
	c += 2;
	head->oh_stamp = uget2(c);
	c += 2;
	head->oh_flags = uget2(c);
	c += 2;
	head->oh_nsect = uget2(c);
	c += 2;
	head->oh_nrelo = uget2(c);
	c += 2;
	head->oh_nname = uget2(c);
	c += 2;
	head->oh_nemit = get4(c);
	c += 4;
	head->oh_nchar = get4(c);
	return 1;
}

/* Read an ack.out section header. */

int rsect(FILE* f, struct outsect* sect)
{
	char buf[SZ_SECT], *c;

	if (fread(buf, sizeof(buf), 1, f) != 1)
		return 0;

	c = buf;
	sect->os_base = get4(c);
	c += 4;
	sect->os_size = get4(c);
	c += 4;
	sect->os_foff = get4(c);
	c += 4;
	sect->os_flen = get4(c);
	c += 4;
	sect->os_lign = get4(c);
	return 1;
}

/*
 * Read the ack.out symbol table and string area.  Count symbols.
 * Seek back to the current file position.
 */
int rnames(FILE* f)
{
	long told;
	uint64_t name_offset, char_offset, char_end;
	int i;

	/* If no symbols, then do nothing successfully. */
	if (outhead.oh_nname == 0)
		return 1;

	/* Seek to the symbol table. */
	told = ftell(f);
	if (told == -1)
		return 0;
	name_offset = SZ_HEAD + (uint64_t)outhead.oh_nsect * SZ_SECT
	    + outhead.oh_nemit + (uint64_t)outhead.oh_nrelo * SZ_RELO;
	char_offset = name_offset + (uint64_t)outhead.oh_nname * SZ_NAME;
	char_end = char_offset + outhead.oh_nchar;
	if (char_offset > UINT32_MAX || char_end > UINT64_C(0x100000000))
		fatal("ACK symbol table exceeds 32-bit file offsets.");
	if (name_offset > LONG_MAX)
		fatal("symbol table exceeds host seek range.");
	ack_off_char = (uint32_t)char_offset; /* for cvname() */
	if (fseek(f, (long)name_offset, SEEK_SET))
		return 0;

	/* Using calloc(a, b) to check if a * b would overflow. */
	outname = calloc(outhead.oh_nname, sizeof(outname[0]));
	if (outname == NULL)
		fatal("out of memory.");
	for (i = 0; i < outhead.oh_nname; i++)
	{
		char buf[SZ_NAME], *c;
		if (fread(buf, SZ_NAME, 1, f) != 1)
			return 0;
		c = buf;
		{
			uint32_t offset = get4(c);
			if (offset && (offset < char_offset || offset >= char_end))
				fatal("symbol name is outside the string table.");
			#if LONG_MAX < UINT32_MAX
			if (offset > (uint32_t)LONG_MAX)
				fatal("symbol name exceeds host offset range.");
			#endif
			outname[i].on_foff = (long)offset;
		}
		c += 4;
		outname[i].on_type = uget2(c);
		c += 2;
		outname[i].on_desc = uget2(c);
		c += 2;
		outname[i].on_valu = get4(c);
		if (outname[i].on_type & S_STB)
		{
			nstab++;
		}
		else
		{
			nsym++;
			if (!(outname[i].on_type & S_EXT))
				nlocal++;
		}
	}

	stringarea = malloc(outhead.oh_nchar ? outhead.oh_nchar : 1);
	if (stringarea == NULL)
		fatal("out of memory.");
	if (outhead.oh_nchar && fread(stringarea, outhead.oh_nchar, 1, f) != 1)
		return 0;

	if (fseek(f, told, SEEK_SET))
		return 0;
	return 1;
}

int main(int argc, char* argv[])
{
	bool split = false;
	uint32_t load_base;
	unsigned int phnum;

	input = stdin;
	output = stdout;
	program = argv[0];

	/* Read in and process any flags. */

	while ((argc > 1) && (argv[1][0] == '-'))
	{
		switch (argv[1][1])
		{
			case 'a':
				elfabi = option_value(&argv[1][2], 'a', 8);
				break;

			case 'b':
				bigendian = 1;
				break;

			case 'h':
				fprintf(
				    stderr,
				    "%s: Syntax: aelflod [-a<number>] [-b] [-h] [-l]\n\t[-m<number>] [-f<number>] [-s] [-v] "
				    "<inputfile> <outputfile>\n",
				    program);
				exit(0);

			case 'l':
				bigendian = 0;
				break;

			case 'm':
				elfmachine = option_value(&argv[1][2], 'm', 16);
				break;

			case 'f':
				elfflags = option_value(&argv[1][2], 'f', 32);
				break;

			case 's':
				if (argv[1][2])
					goto syntaxerror;
				split = true;
				break;

			case 'v':
				verbose = true;
				break;

			default:
			syntaxerror:
				fatal("syntax error --- try -h for help");
		}

		argv++;
		argc--;
	}

	if (split && (bigendian || elfabi != 3 || elfmachine != 3))
		fatal("-s requires little-endian Linux i386.");

	/* Process the rest of the arguments. */

	switch (argc)
	{
		case 1: /* No parameters --- read from stdin, write to stdout. */
			break;

		case 3: /* Both input and output files specified. */
			outputfile = argv[2];
			/* fall through */

		case 2: /* Input file specified. */
			input = fopen(argv[1], "rb");
			if (!input)
				fatal("unable to open input file.");
			break;

		default:
			goto syntaxerror;
	}

	/* Read and check the ack.out file header. */

	if (!rhead(input, &outhead))
		fatal("failed to read file header.");
	if (BADMAGIC(outhead))
		fatal("this isn't an ack object file.");
	if (HAS_WIDE_MARKER(outhead))
		fatal("wide object not supported\n");
	if (outhead.oh_nrelo > 0)
		fprintf(stderr, "Warning: relocation information present.");
	if (!((outhead.oh_nsect == NUM_SEGMENTS) || (outhead.oh_nsect == (NUM_SEGMENTS + 1))))
		fatal("the input file must have %d sections, not %u.", NUM_SEGMENTS, outhead.oh_nsect);

	/* Read in the section headers. */

	{
		int i;
		for (i = 0; i < outhead.oh_nsect; i++)
		{
			if (!rsect(input, &outsect[i]))
				fatal("failed to read section header %d.", i);
			if (!outsect[i].os_lign || (outsect[i].os_lign & (outsect[i].os_lign - 1)))
				fatal("section %d has invalid alignment.", i);
			if ((uint64_t)outsect[i].os_base + outsect[i].os_size > UINT64_C(0x100000000))
				fatal("section %d exceeds the 32-bit address space.", i);
			if (outsect[i].os_flen > outsect[i].os_size)
				fatal("section %d has more file data than memory.", i);
		}
	}

	/* A few checks */

	if (outsect[BSS].os_flen != 0)
		fatal("the bss space contains initialized data.");

	if (!follows(&outsect[BSS], &outsect[DATA]))
		fatal("the bss segment must follow the data segment.");

	if (!follows(&outsect[ROM], &outsect[TEXT]))
		fatal("the rom segment must follow the text segment.");

	if (!follows(&outsect[DATA], &outsect[ROM]))
		fatal("the data segment must follow the rom segment.");

	/* Check for an optional end segment (which is otherwise
	 * ignored). */

	if (outhead.oh_nsect == (NUM_SEGMENTS + 1))
	{
		if (!follows(&outsect[NUM_SEGMENTS], &outsect[BSS]))
			fatal("end segment must follow bss");
		if (outsect[NUM_SEGMENTS].os_size != 0)
			fatal("end segment must be empty");
	}

	/* Ensure the base address doesn't overlap the file header. */

	phnum = split ? 3 : 1;
	code_offset = outsect[TEXT].os_base & (split ? I386_PAGE_SIZE - 1 : 0x1FFF);
	load_base = outsect[TEXT].os_base - code_offset;
	if (code_offset < (ELF_HEADER_SIZE + PROGRAM_HEADER_SIZE * phnum))
		fatal("base address too small --- overlaps ELF header");

	/* Absolute addresses are fixed by the linker. The converter cannot
	 * round DATA up without invalidating references to it. */
	if (split && outsect[DATA].os_base % I386_PAGE_SIZE)
		fatal("linux386 DATA must start on a 4096-byte boundary.");

	/* Rationalise the memory sizes. */

	outsect[TEXT].os_size = outsect[ROM].os_base - outsect[TEXT].os_base;
	outsect[ROM].os_size = outsect[DATA].os_base - outsect[ROM].os_base;
	outsect[DATA].os_size = outsect[BSS].os_base - outsect[DATA].os_base;
	{
		uint64_t bss_size = align(outsect[BSS].os_size, outsect[BSS].os_lign);
		uint64_t file_size = (uint64_t)code_offset + outsect[TEXT].os_size
		    + outsect[ROM].os_size + outsect[DATA].os_size;
		if ((uint64_t)outsect[BSS].os_base + bss_size > UINT64_C(0x100000000))
			fatal("aligned bss exceeds the 32-bit address space.");
		stab_offset = file_offset(file_size);
		if (file_size + bss_size > UINT32_MAX)
			fatal("ELF segment memory size exceeds 32 bits.");
		memory_size = (uint32_t)(file_size + bss_size);
		outsect[BSS].os_size = (uint32_t)bss_size;
	}

	/* Read the symbol table, then seek back to the section data. */
	if (!rnames(input))
		fatal("failed to read symbol table.");

	/* If we have symbols, then calculate some offsets. */

	if (outhead.oh_nname)
	{
		sh_count = NUM_ELF_SECTIONS;
		shstrtab_nr = N_SHSTRTAB;
		shstrtab_size = sizeof(shstrtab);
		if (nstab == 0)
		{
			/* Skip .stab and .stabstr */
			sh_count -= 2;
			shstrtab_nr -= 2;
			shstrtab_size -= (sh_name[N_SYMTAB] - sh_name[N_STAB]);
		}

		symtab_offset = file_offset((uint64_t)stab_offset + STAB_SYMBOL_SIZE * nstab);
		strtab_offset = file_offset((uint64_t)symtab_offset + ELF_SYMBOL_SIZE * nsym);
		/* the + 1 because we prepend a '\0' */
		shstrtab_offset = file_offset((uint64_t)strtab_offset + 1 + outhead.oh_nchar);
		sh_offset = file_offset((uint64_t)shstrtab_offset + shstrtab_size);
		file_offset((uint64_t)sh_offset + (uint64_t)sh_count * SECTION_HEADER_SIZE);
	}

	/* Keep an existing destination intact until all layout checks pass. */
	if (outputfile)
	{
		output = fopen(outputfile, "wb");
		if (!output)
			fatal("unable to open output file.");
		output_created = true;
	}

	/* Write out the ELF file header. */

	writef(elf_le_ident_string, 4, 1);
	emit8(1); /* class = ELFCLASS32 */
	emit8(bigendian ? 2 : 1); /* endianness */
	emit8(1); /* ELF version */
	emit8(elfabi); /* ABI */
	emit8(0); /* ABI version */
	emit8(0);
	emit16(0); /* padding... */
	emit32(0); /* ...to offset 0x10 */

	emit16(2); /* type = ET_EXEC */
	emit16(elfmachine); /* machine */
	emit32(1); /* ELF version again */
	emit32(outsect[TEXT].os_base); /* entry point */
	emit32(ELF_HEADER_SIZE); /* program header offset */
	emit32(sh_offset); /* section header offset */
	emit32(elfflags); /* flags */
	emit16(ELF_HEADER_SIZE); /* elf header size */
	emit16(PROGRAM_HEADER_SIZE); /* program header entry size */
	emit16(phnum); /* number of program header entries */
	emit16(SECTION_HEADER_SIZE); /* section header entry size */
	emit16(sh_count); /* number of section header entries */
	emit16(shstrtab_nr); /* section header string table index  */

	if (split)
	{
		/* TEXT and ROM occupy complete pages before DATA. BSS adds
		 * memory to the writable mapping but no bytes to the file. */
		uint32_t data = outsect[DATA].os_base;
		uint32_t offset = data - load_base;
		emitphdr(PT_LOAD, 0, load_base, offset, offset, PF_R | PF_X, I386_PAGE_SIZE);
		emitphdr(PT_LOAD, offset, data, stab_offset - offset, memory_size - offset,
		    PF_R | PF_W, I386_PAGE_SIZE);
		emitphdr(PT_GNU_STACK, 0, 0, 0, 0, PF_R | PF_W, 4);
	}
	else
		emitphdr(PT_LOAD, 0, load_base, stab_offset, memory_size, PF_R | PF_W | PF_X, 0);

	/* Write padding until the code start. */

	{
		static const unsigned char padding[0x2000] = { 0 };
		writef(padding, 1, code_offset - ELF_HEADER_SIZE
		    - PROGRAM_HEADER_SIZE * phnum);
	}

	/* Write out the actual data. */

	emits(&outsect[TEXT]);
	emits(&outsect[ROM]);
	emits(&outsect[DATA]);

	/* Write out the symbol table and section headers. */

	if (outhead.oh_nname)
	{
		int i;
		if (nstab)
			emit_stab();
		emit_symtab();
		emit_strtab();
		emit_shstrtab();
		for (i = 0; i < NUM_ELF_SECTIONS; i++)
			emit_sh(i);
	}

	if (fflush(output) || ferror(output))
		fatal("output write error");
	if (outputfile)
	{
		int result = fclose(output);
		output = NULL;
		if (result)
			fatal("output write error");
		/* mode = 0755 in standard UNIX */
		chmod(outputfile, S_IRWXU | S_IRGRP | S_IXGRP | S_IROTH | S_IXOTH);
	}

	/* Summarise what we've done. */

	if (verbose)
	{
		uint32_t ss = 0;
		printf("        address  length\n");
		printf(
		    " ehdr : %08" PRIx32 " %08" PRIx32 "\n", load_base, code_offset);
		printf(
		    " text : %08" PRIx32 " %08" PRIx32 "\n", outsect[TEXT].os_base, outsect[TEXT].os_size);
		printf(" rom  : %08" PRIx32 " %08" PRIx32 "\n", outsect[ROM].os_base, outsect[ROM].os_size);
		printf(
		    " data : %08" PRIx32 " %08" PRIx32 "\n", outsect[DATA].os_base, outsect[DATA].os_size);
		printf(" bss  : %08" PRIx32 " %08" PRIx32 "\n", outsect[BSS].os_base, outsect[BSS].os_size);
		ss += outsect[TEXT].os_size;
		ss += outsect[ROM].os_size;
		ss += outsect[DATA].os_size;
		ss += outsect[BSS].os_size;
		printf("TOTAL :          %08" PRIx32 "\n", ss);
	}

	return 0;
}
